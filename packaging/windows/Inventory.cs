// Only the known installation tree is in scope. No recursive removal of user directories.
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;

internal sealed class Inventory {
    internal const string Marker = ".forge-install";
    internal readonly string Root;
    internal string Id { get; private set; }
    readonly SortedDictionary<string,string> files =
        new SortedDictionary<string,string>(StringComparer.OrdinalIgnoreCase);
    static readonly string[] AllowedDirs = { "runtime", "packages", "app", "docs", "examples" };
    static readonly string[] AllowedFiles = {
        "Forge.exe", "LICENSE", "NOTICE", "README.md", "README.zh-CN.md",
        "sbom.cdx.json", "CHANGELOG.md", "Forge.portable"
    };
    internal Inventory(string directory) {
        Root = Path.GetFullPath(directory).TrimEnd(Path.DirectorySeparatorChar);
        Id = Guid.NewGuid().ToString("N").Substring(0,12);
        if (Root.Length < 4 || Root.StartsWith("\\") || !Directory.Exists(Root) || Reparse(Root))
            throw new ArgumentException();
    }

    static bool Reparse(string path) {
        return (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0;
    }

    static string Hex(byte[] digest) {
        return BitConverter.ToString(digest).Replace("-", "").ToLowerInvariant();
    }

    static string Digest(string file) {
        using (var stream = new FileStream(file, FileMode.Open, FileAccess.Read, FileShare.Read))
        using (var sha = SHA256.Create()) return Hex(sha.ComputeHash(stream));
    }

    internal void Record(string path, byte[] digest) {
        string key = path.Substring(Root.Length + 1).Replace('\\', '/');
        if (!String.Equals(PathFor(key, false), path, StringComparison.OrdinalIgnoreCase))
            throw new InvalidDataException();
        files[key] = Hex(digest);
    }

    internal void Text(string key, string body) {
        string path = PathFor(key, false);
        File.WriteAllText(path, body, Encoding.ASCII);
        files[key] = Digest(path);
    }

    string PathFor(string key, bool checkParents) {
        string[] parts = key.Split('/');
        if (parts.Length == 1 ? !AllowedFiles.Contains(key) : !AllowedDirs.Contains(parts[0]))
            throw new InvalidDataException();
        string current = Root;
        foreach (string part in parts) {
            if (String.IsNullOrEmpty(part) || part.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 ||
                part.EndsWith(".") || part.EndsWith(" ")) throw new InvalidDataException();
            current = Path.Combine(current, part);
            if (checkParents && (File.Exists(current) || Directory.Exists(current)) && Reparse(current))
                throw new InvalidDataException();
        }
        return current;
    }

    // A writable manifest alone must never grant permission to remove an extra file.
    // Rebuild both exact path-and-hash tables and compare against this installer.
    void CheckTables() {
        var runtime = new StringBuilder();
        var payload = new StringBuilder();
        using (var sha = SHA256.Create()) {
            foreach (string key in files.Keys.OrderBy(k => k, StringComparer.Ordinal)) {
                if (key == "Forge.portable") {
                    if (files[key] != Hex(sha.ComputeHash(Encoding.ASCII.GetBytes("Forge CAD portable data v1\n"))))
                        throw new InvalidDataException();
                    continue;
                }
                var row = key.StartsWith("runtime/", StringComparison.Ordinal) ||
                          key.StartsWith("packages/", StringComparison.Ordinal) ? runtime : payload;
                row.Append(files[key]).Append('\t').Append(key).Append('\n');
            }
            if (Hex(sha.ComputeHash(Encoding.UTF8.GetBytes(runtime.ToString()))) != Build.RuntimeTree ||
                Hex(sha.ComputeHash(Encoding.UTF8.GetBytes(payload.ToString()))) != Build.PayloadTree)
                throw new InvalidDataException();
        }
    }

    internal void Write() {
        CheckTables();
        string manifest = Path.Combine(Root, Marker);
        using (var stream = new FileStream(manifest, FileMode.CreateNew, FileAccess.Write))
        using (var writer = new StreamWriter(stream, new UTF8Encoding(false))) {
            writer.WriteLine("TechABJ.ForgeCAD\t1\t" + Build.Version + "\t" + Id);
            foreach (var file in files) writer.WriteLine(file.Value + "\t" + file.Key);
        }
    }

    static bool IsHex(string text, int length) {
        return text.Length == length && text.All(c => "0123456789abcdef".Contains(c));
    }

    internal static Inventory Load(string dir) {
        var list = new Inventory(dir);
        var manifest = new FileInfo(Path.Combine(list.Root, Marker));
        if (!manifest.Exists || manifest.Length > 4194304 || Reparse(manifest.FullName))
            throw new InvalidDataException();
        using (var input = File.OpenText(manifest.FullName)) {
            string[] header = (input.ReadLine() ?? "").Split('\t');
            if (header.Length != 4 || header[0] != "TechABJ.ForgeCAD" || header[1] != "1" ||
                header[2] != Build.Version || !IsHex(header[3], 12)) throw new InvalidDataException();
            list.Id = header[3];
            string row;
            while ((row = input.ReadLine()) != null) {
                string[] fields = row.Split('\t');
                if (fields.Length != 2 || !IsHex(fields[0], 64) || list.files.ContainsKey(fields[1]))
                    throw new InvalidDataException();
                list.PathFor(fields[1], false);
                list.files.Add(fields[1], fields[0]);
            }
        }
        foreach (var key in new [] { "Forge.exe", "app/forge/__init__.py", "runtime/python.exe", "LICENSE" })
            if (!list.files.ContainsKey(key)) throw new InvalidDataException();
        list.CheckTables();
        return list;
    }

    internal bool Portable { get { return files.ContainsKey("Forge.portable"); } }

    internal int Check(bool remove, Action<int> progress) {
        string marker = Path.Combine(Root, Marker);
        int skipped = 0, n = 0;
        var matches = new List<string>();
        var parents = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
        // Forge.exe holds this file open while its Python window is running.
        using (var held = new FileStream(marker, FileMode.Open, FileAccess.Read,
                                        remove ? FileShare.None : FileShare.Read)) {
            foreach (var entry in files) {
                string path = PathFor(entry.Key, true);
                if (!File.Exists(path) || Digest(path) != entry.Value) ++skipped;
                else matches.Add(path);
                if (++n % 40 == 0) progress(80 * n / files.Count);
            }
            if (!remove) return skipped;
            progress(82);
            // Verify every existing path before the first destructive operation.
            // Unknown and locally modified files are never in 'matches'.
            Integration.Configure(this, 0);
            n = 0;
            foreach (string path in matches) {
                string key = path.Substring(Root.Length + 1).Replace('\\','/');
                PathFor(key, true);
                if (File.Exists(path)) {
                    if (Digest(path) != files[key]) { ++skipped; continue; }
                    File.Delete(path);
                }
                for (string dir = Path.GetDirectoryName(path); dir != Root; dir = Path.GetDirectoryName(dir))
                    parents.Add(dir);
                if (++n % 50 == 0) progress(82 + 17 * n / matches.Count);
            }
        }
        foreach (string dir in parents.OrderByDescending(s => s.Length)) {
            if (Directory.Exists(dir) && !Reparse(dir) && !Directory.EnumerateFileSystemEntries(dir).Any())
                Directory.Delete(dir, false);
        }
        File.Delete(marker);
        if (!Directory.EnumerateFileSystemEntries(Root).Any()) Directory.Delete(Root, false);
        progress(100);
        return skipped;
    }
}

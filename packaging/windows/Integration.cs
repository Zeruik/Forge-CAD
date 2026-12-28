// Explicit, current-user options only. A unique ID prevents conflicting version names.
using System;
using System.IO;
using System.Runtime.InteropServices;
using Microsoft.Win32;

internal static class Integration {
    static readonly Environment.SpecialFolder[] Folders = {
        Environment.SpecialFolder.DesktopDirectory, Environment.SpecialFolder.Programs, Environment.SpecialFolder.Startup
    };
    const string Classes = @"Software\Classes\";
    const string OpenWith = Classes + @".forge\OpenWithProgids";
    static string ProgId(Inventory entry) { return "TechABJ.ForgeCAD." + entry.Id; }
    static string PathToApp(Inventory entry) { return Path.Combine(entry.Root, "Forge.exe"); }
    static string Command(Inventory entry) { return "\"" + PathToApp(entry) + "\" \"%1\""; }
    static string Shortcut(Inventory entry, int i) {
        string origin = Environment.GetFolderPath(Folders[i]);
        if (String.IsNullOrEmpty(origin)) throw new IOException();
        return Path.Combine(origin, "Forge " + Build.Version + " (" + entry.Id.Substring(0,6) + ").lnk");
    }

    static bool Link(Inventory entry, int index, bool? create) {
        string path = Shortcut(entry, index);
        bool exists = File.Exists(path);
        if (!exists && create != true) return false;
        if (exists && (File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0)
            throw new InvalidDataException();
        Type cls = Type.GetTypeFromProgID("WScript.Shell", true);
        dynamic shell = Activator.CreateInstance(cls);
        dynamic link = shell.CreateShortcut(path);
        try {
            if (exists) {
                bool mine = String.Equals((string)link.TargetPath, PathToApp(entry), StringComparison.OrdinalIgnoreCase)
                            && String.IsNullOrEmpty((string)link.Arguments);
                if (!mine && create == true) throw new IOException();
                if (mine && create == false) File.Delete(path);
                return mine;
            }
            link.TargetPath = PathToApp(entry);
            link.WorkingDirectory = entry.Root;
            link.Description = "Forge " + Build.Version + " by TechABJ";
            link.Save();
            return true;
        } finally {
            Marshal.FinalReleaseComObject(link);
            Marshal.FinalReleaseComObject(shell);
        }
    }

    static bool Association(Inventory entry, bool? create) {
        string id = ProgId(entry), root = Classes + id;
        string command = root + @"\shell\open\command";
        var user = Registry.CurrentUser;
        bool exists, mine;
        using (var existing = user.OpenSubKey(root)) exists = existing != null;
        using (var key = user.OpenSubKey(command))
            mine = key != null && String.Equals(key.GetValue("") as string, Command(entry), StringComparison.OrdinalIgnoreCase);
        if (!create.HasValue) return mine;
        if (create.Value) {
            if (exists && !mine) throw new IOException();
            using (var k = user.CreateSubKey(command)) k.SetValue("", Command(entry), RegistryValueKind.String);
            using (var k = user.CreateSubKey(root)) k.SetValue("", "Forge CAD project");
            using (var k = user.CreateSubKey(OpenWith)) k.SetValue(id, "", RegistryValueKind.String);
        } else if (mine) {
            using (var k = user.OpenSubKey(OpenWith, true)) {
                if (k != null && k.GetValue(id) as string == "") k.DeleteValue(id, false);
            }
            foreach (string suffix in new[] { @"\shell\open\command", @"\shell\open", @"\shell", "" }) {
                bool empty = false;
                using (var k = user.OpenSubKey(root + suffix, true)) {
                    if (k == null) continue;
                    if (suffix.EndsWith("command") ||
                        (suffix == "" && k.GetValue("") as string == "Forge CAD project")) k.DeleteValue("", false);
                    empty = k.SubKeyCount == 0 && k.ValueCount == 0;
                }
                if (empty) user.DeleteSubKey(root + suffix, false);
            }
        }
        return mine;
    }

    internal static int Current(Inventory entry) {
        if (entry.Portable || !File.Exists(Path.Combine(entry.Root, ".forge-links"))) return 0;
        int result = 0;
        for (int i = 0; i < Folders.Length; ++i) if (Link(entry, i, null)) result |= 1 << i;
        if (Association(entry, null)) result |= 8;
        return result;
    }

    internal static void Configure(Inventory entry, int flags) {
        if (entry.Portable) return;
        string path = Path.Combine(entry.Root, ".forge-links");
        if (File.Exists(path)) {
            if ((File.GetAttributes(path) & FileAttributes.ReparsePoint) != 0 || File.ReadAllText(path) != entry.Id)
                throw new InvalidDataException();
        } else {
            if (flags == 0) return;
            using (var file = new StreamWriter(new FileStream(path, FileMode.CreateNew, FileAccess.Write)))
                file.Write(entry.Id);
        }
        for (int i = 0; i < Folders.Length; ++i) Link(entry, i, (flags & (1 << i)) != 0);
        Association(entry, (flags & 8) != 0);
        if (flags == 0) File.Delete(path);
    }
}

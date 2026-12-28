// Private per-user installation. The executable carries only original Forge assets.
// Downloaded archives are pinned to their reviewed byte lengths and SHA-256 digests.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Reflection;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class Setup : Form {
    static readonly bool Chinese = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "zh";
    static string T(string en, string zh) { return Chinese ? zh : en; }
    static string Root { get { return AppDomain.CurrentDomain.BaseDirectory; } }
    static readonly string LocalCache = Path.Combine(Root, "packages");
    readonly TextBox path = new TextBox();
    readonly Label status = new Label();
    readonly ProgressBar bar = new ProgressBar();
    readonly CheckBox offline = new CheckBox();
    readonly CheckBox portable = new CheckBox();
    readonly Choices integrations = new Choices();
    readonly Button manage = new Button();
    readonly Button action = new Button();
    readonly Button browse = new Button();
    readonly Button cancel = new Button();
    bool busy;
    bool installed;
    volatile bool stopped;

    Setup() {
        SuspendLayout();
        Text = "Forge  " + Build.Version + T("   •   Setup", "   •   安装");
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Font = new Font("Segoe UI", 10);
        ClientSize = new Size(570, 499);
        StartPosition = FormStartPosition.CenterScreen;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.FromArgb(249,249,246);
        var head = new Panel { BackColor = Color.FromArgb(21,25,28), Dock = DockStyle.Top, Height = 70 };
        head.Controls.Add(new PictureBox { Image = Icon.ToBitmap(), Left = 22, Top = 18,
                           Width = 36, Height = 36, SizeMode = PictureBoxSizeMode.Zoom });
        head.Controls.Add(new Label { Text = "Forge", Font = new Font("Segoe UI", 19, FontStyle.Bold),
                           ForeColor = Color.White, Left = 68, Top = 14, AutoSize = true });
        head.Controls.Add(new Label { Text = Build.Version + "    /    TechABJ", AutoSize = true,
                           ForeColor = Color.Gainsboro, Left = 408, Top = 25 });
        Controls.Add(head);
        Controls.Add(new Label { Left = 24, Top = 87, Width = 525, Height = 46,
            Text = T("Choose a new folder. Setup verifies 145 MB of libraries "
                + "from python.org and PyPI. No admin access needed.",
                "请选择新文件夹。安装时从 python.org 和 PyPI 下载并校验约 145 MB 的组件。无需管理员权限。") });
        path.SetBounds(24, 139, 411, 30);
        path.Text = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                                 "Programs", "Forge-CAD", Build.Version);
        Controls.Add(path);
        browse.SetBounds(445, 138, 101, 29);
        browse.Text = T("Browse…", "选择目录…");
        browse.Click += delegate {
            using (var pick = new FolderBrowserDialog()) {
                pick.Description = T("Forge will create a new versioned folder here.", "将在所选目录内新建版本文件夹。");
                if (pick.ShowDialog(this) == DialogResult.OK)
                    path.Text = Path.Combine(pick.SelectedPath, "Forge-" + Build.Version);
            }
        };
        Controls.Add(browse);
        offline.SetBounds(24,180,525,24);
        offline.Text = T("Offline • use packages beside this installer",
                         "离线安装 • 使用安装程序同目录下的 packages 文件夹");
        offline.Checked = Directory.Exists(LocalCache);
        Controls.Add(offline);
        portable.SetBounds(24,207,525,24);
        portable.Text = T("Portable • local data, no Windows integration",
                          "便携模式 • 在程序目录内保存恢复数据，不集成到 Windows");
        portable.CheckedChanged += delegate { integrations.Enabled = !portable.Checked; };
        Controls.Add(portable);
        integrations.SetBounds(21,240,528,66);
        Controls.Add(integrations);
        status.SetBounds(24,314,522,61);
        status.Text = T("See NOTICE for CPython (PSF), OCP (Apache-2.0), "
                       + "OCCT (LGPL-2.1 with exception) and Qt (LGPL-3.0).",
                       "各组件保留其许可。CPython (PSF)、OCP (Apache-2.0)、OCCT (LGPL-2.1 附例外)、Qt (LGPL-3.0)。详见 NOTICE。");
        Controls.Add(status);
        bar.SetBounds(24,382,522,9);
        Controls.Add(bar);
        action.SetBounds(397,418,149,43);
        action.Text = T("Install Forge", "安装 Forge");
        action.BackColor = Color.FromArgb(217,116,60);
        action.FlatStyle = FlatStyle.Flat;
        action.FlatAppearance.BorderSize = 0;
        action.Click += InstallClicked;
        Controls.Add(action);
        cancel.SetBounds(283,418,100,43);
        cancel.Text = T("Cancel", "取消");
        cancel.Click += delegate { if (!busy) Close(); else Stop(); };
        Controls.Add(cancel);
        FormClosing += (sender, e) => { if (busy) { e.Cancel = true; Stop(); } };
        manage.SetBounds(24,418,232,43);
        manage.Text = T("Manage or uninstall…", "管理已有版本或卸载…");
        manage.Click += delegate {
            using (var dialog = new Maintenance(path.Text)) {
                dialog.ShowDialog(this);
                if (!File.Exists(Path.Combine(path.Text, "Forge.exe"))) {
                    installed = false;
                    path.Enabled = browse.Enabled = offline.Enabled = portable.Enabled = true;
                    integrations.Enabled = !portable.Checked;
                    action.Text = T("Install Forge", "安装 Forge");
                    cancel.Text = T("Cancel", "取消");
                    bar.Value = 0;
                    status.Text = T("Choose a new install location.", "请选择新的安装位置。");
                }
            }
        };
        Controls.Add(manage);
        ResumeLayout(true);
    }

    protected override void OnLoad(EventArgs e) {
        base.OnLoad(e);
        // .NET Framework may scale a fixed Label's preferred size twice on a high-DPI host.
        // Reflow inside the neighbouring controls, using the actual measured form size.
        foreach (Control control in Controls) {
            if (!(control is Label)) continue;
            int next = control == status ? bar.Top : path.Top;
            control.Size = new Size(ClientSize.Width - 2*control.Left, next-control.Top-4);
        }
    }

    void Stop() {
        stopped = true;
        cancel.Enabled = false;
        status.Text = T("Cancelling…", "正在取消…");
    }

    async void InstallClicked(object sender, EventArgs e) {
        if (installed) {
            Process.Start(new ProcessStartInfo(Path.Combine(path.Text, "Forge.exe")) { UseShellExecute = false });
            Close();
            return;
        }
        if (busy) return;
        busy = true;
        stopped = false;
        string target = path.Text;
        bool portableMode = portable.Checked;
        int fields = portableMode ? 0 : integrations.Flags;
        string cache = offline.Checked ? LocalCache : null;
        portable.Enabled = integrations.Enabled = manage.Enabled = false;
        path.Enabled = browse.Enabled = action.Enabled = offline.Enabled = false;
        try {
            await Task.Run(() => Install(target, cache, portableMode, (s, n) => {
                BeginInvoke(new Action(() => { if (!stopped) { status.Text = s; bar.Value = n; } }));
                if (stopped) throw new OperationCanceledException();
            }));
            installed = true;
            status.Text = T("Installed. Open Forge.exe in the chosen folder to start again.",
                            "已安装。下次可在所选文件夹中双击 Forge.exe。");
            if (fields != 0) {
                try { Integration.Configure(Inventory.Load(target), fields); }
                catch (Exception) {
                    status.Text = T("Installed. Review Windows options under Manage.", "已安装。请在管理窗口核对 Windows 选项。");
                }
            }
            bar.Value = 100;
            action.Text = T("Launch Forge", "启动 Forge");
            cancel.Text = T("Close", "关闭");
        } catch (OperationCanceledException) {
            status.Text = T("Installation cancelled.", "已取消安装。");
            bar.Value = 0;
        } catch (Exception ex) {
            status.Text = Friendly(ex) + " (" + Step + "/" + (ex.HResult & 65535) + ")";
            bar.Value = 0;
        } finally {
            busy = false;
            cancel.Enabled = action.Enabled = true;
            path.Enabled = browse.Enabled = offline.Enabled = portable.Enabled = !installed;
            integrations.Enabled = !installed && !portable.Checked;
            manage.Enabled = true;
        }
    }

    static string Friendly(Exception ex) {
        if (ex is InvalidDataException) return T("Archive integrity check failed. Get a fresh copy.", "安装文件校验失败，请重新获取。");
        if (ex is WebException) return T("Could not retrieve the runtime. Retry or choose offline installation.", "无法获取运行库，请重试或选择离线安装。");
        if (ex is FileNotFoundException) return T("A required offline package is missing.", "离线目录中缺少必要组件。");
        if (ex is ArgumentException) return T("Choose a new, unused local folder with a shorter path.", "请选择尚未使用且路径较短的本地文件夹。");
        if (ex is ApplicationException) return T("Runtime check failed. See the troubleshooting guide.", "运行时检查失败，请查看故障排查说明。");
        return T("Unable to install. Check disk space and write permissions.", "无法安装，请检查磁盘空间和写入权限。");
    }

    static void Verify(string path, long length, string hash) {
        using (var stream = File.OpenRead(path))
        using (var sha = SHA256.Create()) {
            if (stream.Length != length || BitConverter.ToString(sha.ComputeHash(stream)).Replace("-", "").ToLowerInvariant() != hash)
                throw new InvalidDataException();
        }
    }

    static void Fetch(string url, string file, long length, Action<double> update) {
        var uri = new Uri(url);
        if (uri.Scheme != "https" || !(uri.Host == "www.python.org" || uri.Host == "files.pythonhosted.org"))
            throw new InvalidDataException();
        for (int attempt = 0; attempt < 3; ++attempt) {
            long current = File.Exists(file) ? new FileInfo(file).Length : 0L;
            if (current == length) return;
            if (current > length) throw new InvalidDataException();
            var request = (HttpWebRequest)WebRequest.Create(uri);
            request.UserAgent = "Forge-Setup/" + Build.Version;
            request.AllowAutoRedirect = false;
            request.Timeout = request.ReadWriteTimeout = 100000;
            if (current > 0) request.AddRange(current);
            try {
                using (var response = (HttpWebResponse)request.GetResponse()) {
                    if (response.StatusCode == HttpStatusCode.OK) current = 0;
                    else if (response.StatusCode != HttpStatusCode.PartialContent ||
                        !(response.Headers["Content-Range"] ?? "").StartsWith("bytes " + current + "-"))
                        throw new InvalidDataException();
                    using (var input = response.GetResponseStream())
                    using (var output = new FileStream(file, current == 0 ? FileMode.Create : FileMode.Append,
                                                       FileAccess.Write, FileShare.None)) {
                        int count;
                        byte[] buf = new byte[131072];
                        while ((count = input.Read(buf, 0, buf.Length)) > 0) {
                            current += count;
                            if (current > length) throw new InvalidDataException();
                            output.Write(buf, 0, count);
                            update((double)current / length);
                        }
                    }
                }
                if (current == length) return;
            } catch (WebException) { if (attempt == 2) throw; }
        }
        throw new InvalidDataException();
    }

    static void Expand(Stream input, string directory, Inventory inventory, Action<int> tick) {
        string prefix = Path.GetFullPath(directory) + Path.DirectorySeparatorChar;
        Directory.CreateDirectory(directory);
        using (var archive = new ZipArchive(input, ZipArchiveMode.Read)) {
            int n = 0;
            foreach (var entry in archive.Entries) {
                string key = entry.FullName;
                string path = Path.GetFullPath(Path.Combine(directory, key));
                if (Path.IsPathRooted(key) || key.Contains(":") || key.Contains("\\") ||
                    !path.StartsWith(prefix, StringComparison.OrdinalIgnoreCase)) throw new InvalidDataException();
                if (key.EndsWith("/")) continue;
                Directory.CreateDirectory(Path.GetDirectoryName(path));
                using (var source = entry.Open())
                using (var dest = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                using (var sha = SHA256.Create())
                using (var writer = new CryptoStream(dest, sha, CryptoStreamMode.Write)) {
                    source.CopyTo(writer);
                    writer.FlushFinalBlock();
                    inventory.Record(path, sha.Hash);
                }
                if (++n % 32 == 0) tick(100 * n / archive.Entries.Count);
            }
        }
    }

    static int Step;
    static void Install(string destination, string cache, bool portableMode, Action<string, int> progress) {
        Step = 1;
        if (!Environment.Is64BitOperatingSystem || !Path.IsPathRooted(destination) ||
            destination.Length < 4 || !Char.IsLetter(destination[0]) || destination[1] != ':' ||
            (destination[2] != Path.DirectorySeparatorChar && destination[2] != Path.AltDirectorySeparatorChar) ||
            destination.StartsWith("\\") || destination.Trim().Length < 4) throw new ArgumentException();
        string target = Path.GetFullPath(destination).TrimEnd(Path.DirectorySeparatorChar);
        if (target.Length > 100 || File.Exists(target) || Directory.Exists(target)) throw new ArgumentException();
        string parent = Path.GetDirectoryName(target);
        Directory.CreateDirectory(parent);
        string suffix = ".forge-install-" + Guid.NewGuid().ToString("N").Substring(0,12);
        string stage = Path.GetFullPath(Path.Combine(parent, suffix));
        if (Directory.Exists(stage) || Path.GetDirectoryName(stage) != parent) throw new IOException();
        Directory.CreateDirectory(stage);
        try {
            var inventory = new Inventory(stage);
            int i = 0;
            foreach (var item in Build.Files) {
                string name = item[0], digest = item[1], url = item[2];
                long size = long.Parse(item[3], CultureInfo.InvariantCulture);
                string archive = Path.Combine(cache ?? stage, name);
                string label = T("Checking ", "正在检查 ") + item[4];
                int start = i++ * 16;
                Step = i + 1;
                progress(label, start);
                if (cache == null) Fetch(url, archive, size, p => progress(label, start + (int)(p * 9)));
                Verify(archive, size, digest);
                progress(label, start + 9);
                using (var input = File.OpenRead(archive)) {
                    Expand(input, Path.Combine(stage, item[4] == "CPython" ? "runtime" : "packages"), inventory,
                           p => progress(label, start + 9 + p*7/100));
                }
                if (cache == null) File.Delete(archive);
            }
            Step = 7;
            progress(T("Installing the workbench…", "正在安装工作台…"), 82);
            using (var data = Assembly.GetExecutingAssembly().GetManifestResourceStream("ForgePayload"))
                Expand(data, stage, inventory, n => {});
            inventory.Text("runtime/python314._pth",
                "python314.zip\r\n.\r\n..\\app\r\n..\\packages\r\n");
            if (portableMode) inventory.Text("Forge.portable", "Forge CAD portable data v1\n");
            inventory.Write();
            Step = 8;
            progress(T("Checking runtime libraries…", "正在检查运行库…"), 92);
            var probe = new ProcessStartInfo(Path.Combine(stage, "runtime", "python.exe"),
                "-I -B -X utf8 -c \"import forge.app, forge.kernel, PySide6.QtSvg\"");
            probe.WorkingDirectory = stage;
            probe.UseShellExecute = false;
            probe.CreateNoWindow = true;
            using (var test = Process.Start(probe)) {
                if (!test.WaitForExit(150000)) { test.Kill(); test.WaitForExit(); throw new ApplicationException(); }
                if (test.ExitCode != 0) throw new ApplicationException();
            }
            Step = 9;
            progress(T("Finalizing…", "正在完成…"), 98);
            for (int attempt = 0; ; ++attempt) {
                try { Directory.Move(stage, target); break; }
                catch (IOException) {
                    if (attempt >= 72 || Directory.Exists(target) || File.Exists(target)) throw;
                }
                catch (UnauthorizedAccessException) {
                    if (attempt >= 72 || Directory.Exists(target) || File.Exists(target)) throw;
                }
                // AV / filesystem filters can hold a just-probed DLL open. Keep the destination
                // unpublished, the cancel control responsive and the retry window bounded.
                progress(T("Waiting for Windows to release files…", "正在等待 Windows 释放文件…"), 98);
                Thread.Sleep(Math.Min(1000, 100 + 50 * attempt));
            }
        } finally {
            // Only the unique sibling allocated by this invocation may be removed.
            if (Directory.Exists(stage) && Path.GetDirectoryName(stage) == parent &&
                Path.GetFileName(stage) == suffix && (File.GetAttributes(stage) & FileAttributes.ReparsePoint) == 0)
                for (int attempt = 0; ; ++attempt) {
                    try { Directory.Delete(stage, true); break; }
                    catch (IOException) { if (attempt >= 6) { Step = 10; throw; } }
                    catch (UnauthorizedAccessException) { if (attempt >= 6) { Step = 10; throw; } }
                    Thread.Sleep(200);
                }
        }
    }

    [STAThread]
    static int Main(string[] args) {
        if (args.Length == 0) {
            Application.EnableVisualStyles();
            Application.SetCompatibleTextRenderingDefault(false);
            Application.Run(new Setup());
            return 0;
        }
        if (args.Length == 2 && (args[0] == "--verify" || args[0] == "--remove")) {
            try {
                var entry = Inventory.Load(args[1]);
                int skipped = entry.Check(args[0] == "--remove", value => {});
                return skipped == 0 ? 0 : 11;
            } catch (InvalidDataException) { return 4; }
              catch (Exception) { return 8; }
        }
        bool portableMode = args.Length > 0 && args[args.Length-1] == "--portable";
        if (portableMode) Array.Resize(ref args, args.Length-1);
        // Quiet operation requires an explicit fresh path. --offline never uses the network.
        if ((args.Length == 3 || (args.Length == 5 && args[3] == "--offline")) &&
             args[0] == "--quiet" && args[1] == "--target") {
            try {
                Install(args[2], args.Length == 5 ? Path.GetFullPath(args[4]) : null, portableMode, (s,n) => {});
                return 0;
            } catch (ArgumentException) { return 3; }
              catch (InvalidDataException) { return 4; }
              catch (FileNotFoundException) { return 5; }
              catch (WebException issue) {
                  Console.Error.WriteLine("Setup stage {0}, network status {1}", Step, issue.Status);
                  return 6;
              }
              catch (ApplicationException) { return 7; }
              catch (Exception ex) {
                  Console.Error.WriteLine("Setup stage {0}, {1}, OS status {2}",
                                          Step, ex.GetType().Name, ex.HResult & 65535);
                  return Step * 1000 + (ex.HResult & 65535) % 1000;
              }
        }
        return 2;
    }
}

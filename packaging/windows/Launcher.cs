// Forge desktop launcher. A single app directory, no registry or system Python changes.
using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;

internal static class Launcher {
    [STAThread]
    static int Main(string[] args) {
        string root = AppDomain.CurrentDomain.BaseDirectory;
        string python = Path.Combine(root, "runtime", "pythonw.exe");
        string options = "-I -B -X utf8 -m forge gui";
        string document = null;
        bool probe = false;
        if (File.Exists(Path.Combine(root, "Forge.portable"))) options += " --portable";
        foreach (string flag in args) {
            if (flag == "--self-test") { probe = true; options += " --self-test"; }
            else if (flag == "--private") options += " --private";
            else if (flag == "--zh") options += " --language zh";
            else if (flag == "--en") options += " --language en";
            else if (document == null && Path.IsPathRooted(flag) &&
                     flag.EndsWith(".forge", StringComparison.OrdinalIgnoreCase) &&
                     !flag.Contains("\"") && File.Exists(flag)) document = Path.GetFullPath(flag);
            else return 2;
        }
        if (document != null) options += " \"" + document + "\"";
        try {
            var start = new ProcessStartInfo(python, options);
            start.WorkingDirectory = root;
            start.UseShellExecute = false;
            start.CreateNoWindow = true;
            start.EnvironmentVariables.Remove("PYTHONPATH");
            start.EnvironmentVariables.Remove("PYTHONHOME");
            start.EnvironmentVariables.Remove("QT_PLUGIN_PATH");
            start.EnvironmentVariables.Remove("QT_QPA_PLATFORM_PLUGIN_PATH");
            using (var marker = new FileStream(Path.Combine(root, ".forge-install"),
                                               FileMode.Open, FileAccess.Read, FileShare.Read))
            using (var child = Process.Start(start)) {
                child.WaitForExit();
                if (child.ExitCode == 0 || probe) return child.ExitCode;
            }
        } catch (Exception) {
            // Keep full path names and environment details out of the UI.
        }
        if (probe) return 1;
        MessageBox.Show("Forge could not start. Check the installation with the instructions in README.md.\n"
            + "Forge 启动失败，请参阅 README.zh-CN.md 检查安装。", "Forge",
            MessageBoxButtons.OK, MessageBoxIcon.Warning);
        return 1;
    }
}

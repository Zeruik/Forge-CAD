// Run the built setup assembly's actual forms without changing desktop settings.
// Compile beside a private copy of the packages cache. Use only a trusted local build.
using System;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Imaging;
using System.Globalization;
using System.IO;
using System.Reflection;
using System.Threading;
using System.Windows.Forms;

internal static class SetupAcceptance {
    static T Field<T>(object obj, string name) {
        return (T)obj.GetType().GetField(name, BindingFlags.NonPublic | BindingFlags.Instance).GetValue(obj);
    }

    static void Check(bool condition, string name) {
        if (!condition) throw new InvalidOperationException(name);
        Console.WriteLine("PASS " + name);
    }

    static void Wait(Func<bool> ready) {
        var watch = Stopwatch.StartNew();
        while (!ready()) {
            Application.DoEvents();
            Thread.Sleep(15);
            if (watch.Elapsed.TotalSeconds > 360) throw new TimeoutException();
        }
        Application.DoEvents();
    }

    static void ShowForTest(Form form) {
        form.ShowInTaskbar = false;
        form.StartPosition = FormStartPosition.Manual;
        form.Location = new Point(-30000, -30000);
        form.Opacity = 0;
        form.Show();
        Application.DoEvents();
    }

    static void Capture(Form form, string file) {
        using (var image = new Bitmap(form.Width, form.Height)) {
            form.DrawToBitmap(image, new Rectangle(Point.Empty, image.Size));
            image.Save(file, ImageFormat.Png);
        }
    }

    [STAThread]
    static int Main(string[] args) {
        if (args.Length != 3 && (args.Length != 4 || args[3] != "--layout")) return 2;
        var outDir = Path.GetFullPath(args[1]);
        if (Directory.Exists(outDir)) return 3;
        Directory.CreateDirectory(outDir);
        CultureInfo.DefaultThreadCurrentUICulture = new CultureInfo(args[2]);
        Thread.CurrentThread.CurrentUICulture = CultureInfo.DefaultThreadCurrentUICulture;
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        var binary = Assembly.LoadFrom(Path.GetFullPath(args[0]));
        var target = Path.Combine(outDir, "Forge 应用");
        using (Form setup = (Form)Activator.CreateInstance(binary.GetType("Setup"), true)) {
            TextBox path = Field<TextBox>(setup, "path");
            var offline = Field<CheckBox>(setup, "offline");
            var portable = Field<CheckBox>(setup, "portable");
            var integrations = Field<FlowLayoutPanel>(setup, "integrations");
            var install = Field<Button>(setup, "action");
            var cancel = Field<Button>(setup, "cancel");
            var status = Field<Label>(setup, "status");
            path.Text = "";
            ShowForTest(setup);
            Check(install.Right > setup.ClientSize.Width * 0.9 && install.Bottom > setup.ClientSize.Height * 0.9,
                  "DPI-scaled controls");
            foreach (Control control in setup.Controls) {
                Check(control.Right <= setup.ClientSize.Width && control.Bottom <= setup.ClientSize.Height,
                      "control inside client area");
                if (control is Label) Check(control.GetPreferredSize(control.Size).Height <= control.Height,
                                             "text fits setup");
            }
            Check(offline.Checked && !portable.Checked && integrations.Enabled, "local offline cache");
            Check(integrations.Controls.Count == 4, "four opt-in choices");
            foreach (CheckBox item in integrations.Controls) {
                Check(!item.Checked && item.Bottom <= integrations.ClientSize.Height, "visible and default off");
            }
            Capture(setup, Path.Combine(outDir, "setup.png"));
            if (args.Length == 4) {
                foreach (Control control in setup.Controls) {
                    Console.WriteLine(control.GetType().Name + " " + control.Bounds + " " + control.GetPreferredSize(control.Size));
                }
                setup.Close();
                return 0;
            }
            portable.Checked = true;
            Check(!integrations.Enabled, "portable skips desktop changes");
            path.Text = target;
            install.PerformClick();
            Check(Field<bool>(setup, "busy") && !path.Enabled && !install.Enabled, "install locks input");
            cancel.PerformClick();
            Wait(() => !Field<bool>(setup, "busy"));
            Check(!Directory.Exists(target) && Directory.GetDirectories(outDir, ".forge-install-*").Length == 0,
                "cancel before publication");
            Check(install.Enabled && cancel.Enabled && path.Enabled, "ready after cancellation");
            portable.Checked = false;
            install.PerformClick();
            Wait(() => !Field<bool>(setup, "busy"));
            Console.WriteLine(status.Text);
            Check(Field<bool>(setup, "installed") && File.Exists(Path.Combine(target, "Forge.exe")),
                  "recovered installation");
            Check(!File.Exists(Path.Combine(target, ".forge-links")), "no integration marker");
            using (Form manage = (Form)Activator.CreateInstance(binary.GetType("Maintenance"), new object[] {target})) {
                ShowForTest(manage);
                var verify = Field<Button>(manage, "check");
                Check(!Field<CheckBox>(manage, "purge").Checked && verify.Enabled, "preserve data by default");
                verify.PerformClick();
                Wait(() => !Field<bool>(manage, "busy"));
                string verified = Field<Label>(manage, "status").Text;
                Console.WriteLine(verified);
                Check(verified.EndsWith(" 0") && Field<Button>(manage,"remove").Enabled, "verify maintenance form");
                manage.Close();
            }
            setup.Close();
        }
        return 0;
    }
}

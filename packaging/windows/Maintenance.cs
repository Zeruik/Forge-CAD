// Explicit choices. No machine-wide changes or delegated shell commands.
using System;
using System.Drawing;
using System.Globalization;
using System.IO;
using System.Threading.Tasks;
using System.Windows.Forms;

internal sealed class Choices : FlowLayoutPanel {
    readonly CheckBox[] toggles = new CheckBox[4];
    internal int Flags {
        get {
            int flags = 0;
            for (int i=0; i<toggles.Length; ++i) if (toggles[i].Checked) flags |= 1<<i;
            return flags;
        }
        set {
            for (int i=0; i<toggles.Length; ++i) toggles[i].Checked = (value & (1<<i)) != 0;
        }
    }
    public Choices() {
        bool zh = CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "zh";
        string[] titles = zh
          ? new[] { "桌面快捷方式", "开始菜单", "登录时启动", "添加到 .forge 打开方式" }
          : new[] { "Desktop shortcut", "Start menu", "Start at sign-in", "Open With for .forge" };
        for (int i = 0; i < titles.Length; ++i) {
            toggles[i] = new CheckBox { Text = titles[i], Checked = false, Width = 252, Height = 24 };
            Controls.Add(toggles[i]);
        }
    }
}

internal sealed class Maintenance : Form {
    static string T(string en, string zh) {
        return CultureInfo.CurrentUICulture.TwoLetterISOLanguageName == "zh" ? zh : en;
    }
    readonly TextBox path = new TextBox();
    readonly Choices settings = new Choices();
    readonly CheckBox purge = new CheckBox();
    readonly Label status = new Label();
    readonly Button select = new Button();
    readonly Button check = new Button();
    readonly Button change = new Button();
    readonly Button remove = new Button();
    readonly ProgressBar progress = new ProgressBar();
    Inventory item;
    bool busy;

    public Maintenance(string folder) {
        SuspendLayout();
        Text = "Forge  " + Build.Version + T("   •   Manage", "   •   管理");
        Icon = Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        Font = new Font("Segoe UI", 10);
        ClientSize = new Size(560, 400);
        StartPosition = FormStartPosition.CenterParent;
        FormBorderStyle = FormBorderStyle.FixedDialog;
        MaximizeBox = false;
        AutoScaleDimensions = new SizeF(96, 96);
        AutoScaleMode = AutoScaleMode.Dpi;
        BackColor = Color.FromArgb(249,249,246);
        Controls.Add(new Label { Left = 22, Top = 21, Width = 500,
            Text = T("Select an existing Forge " + Build.Version + " installation.",
                "选择现有 Forge " + Build.Version + " 安装目录。") });
        path.SetBounds(22,54,398,30);
        path.ReadOnly = true;
        Controls.Add(path);
        select.SetBounds(432,53,106,29);
        select.Text = T("Browse…", "选择目录…");
        select.Click += delegate {
            using (var dialog = new FolderBrowserDialog()) {
                dialog.ShowNewFolderButton = false;
                if (dialog.ShowDialog(this) == DialogResult.OK) LoadTarget(dialog.SelectedPath);
            }
        };
        Controls.Add(select);
        settings.SetBounds(20,95,520,64);
        Controls.Add(settings);
        purge.SetBounds(22,170,514,45);
        purge.Text = T("On uninstall, also remove this user's Forge recovery snapshots and task log "
                     + "(shared by non-portable versions).",
                     "卸载时同时清除当前用户的 Forge 恢复快照与任务记录（非便携版之间共享）。");
        Controls.Add(purge);
        status.SetBounds(22,222,512,60);
        Controls.Add(status);
        progress.SetBounds(22,287,516,8);
        Controls.Add(progress);
        check.SetBounds(22,316,148,44);
        check.Text = T("Verify files", "校验文件");
        check.Click += async delegate { await Operate(false); };
        Controls.Add(check);
        change.SetBounds(179,316,184,44);
        change.Text = T("Apply choices", "应用选项");
        change.Click += delegate {
            try {
                Integration.Configure(item, settings.Flags);
                status.Text = T("Current user options updated.", "当前用户的选项已更新。");
            } catch (Exception) {
                status.Text = T("Some options were not applied. Review the selection.", "部分选项未能应用，请核对选择。");
            }
        };
        Controls.Add(change);
        remove.SetBounds(372,316,166,44);
        remove.Text = T("Uninstall…", "卸载…");
        remove.ForeColor = Color.Firebrick;
        remove.Click += async delegate { await Operate(true); };
        Controls.Add(remove);
        FormClosing += (sender, e) => { e.Cancel = busy; };
        ResumeLayout(true);
        LoadTarget(folder);
    }

    protected override void OnLoad(EventArgs e) {
        base.OnLoad(e);
        foreach (Control control in Controls) {
            if (!(control is Label)) continue;
            int next = control == status ? progress.Top : path.Top;
            control.Size = new Size(ClientSize.Width - 2*control.Left, next-control.Top-4);
        }
    }

    void EnabledActions() {
        select.Enabled = !busy;
        check.Enabled = remove.Enabled = purge.Enabled = !busy && item != null;
        settings.Enabled = change.Enabled = !busy && item != null && !item.Portable;
    }

    void LoadTarget(string folder) {
        path.Text = folder;
        purge.Checked = false;
        settings.Flags = 0;
        progress.Value = 0;
        try {
            item = Inventory.Load(folder);
            settings.Flags = Integration.Current(item);
            status.Text = item.Portable ? T("Portable install. Windows integration is disabled.",
                "便携安装未启用 Windows 集成。") : T("These choices apply to your user only.",
                "这些选项仅对当前用户生效。");
        } catch (Exception) {
            status.Text = T("Select a folder with a matching installation manifest.", "请选择含匹配安装清单的文件夹。");
            item = null;
        }
        EnabledActions();
    }

    static void Forget(Inventory entry) {
        string data = entry.Portable ? Path.Combine(entry.Root, "user-data") :
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                         "TechABJ", "ForgeCAD");
        if (!Directory.Exists(data)) return;
        if ((File.GetAttributes(data) & FileAttributes.ReparsePoint) != 0 ||
            File.Exists(Path.Combine(data, "session.lock"))) throw new IOException();
        foreach (string name in new[] { "session.forge", "previous.forge", "tasks.json" }) {
            string file = Path.Combine(data, name);
            if (File.Exists(file) && (File.GetAttributes(file) & FileAttributes.ReparsePoint) == 0)
                File.Delete(file);
        }
    }

    async Task Operate(bool uninstall) {
        if (busy || item == null) return;
        bool erase = purge.Checked;
        if (uninstall) {
            string message = T("Remove the unchanged installed files here? Projects and locally modified files stay.",
                "要移除这里未修改的程序文件吗？工程和修改过的文件将保留。");
            if (erase) message += "\n" + T("Recovery snapshots and task history will be deleted.",
                                              "恢复快照和任务记录也会被删除。");
            if (MessageBox.Show(this, message + "\n" + item.Root, "Forge",
                MessageBoxButtons.YesNo, MessageBoxIcon.Warning, MessageBoxDefaultButton.Button2)
                != DialogResult.Yes) return;
        }
        busy = true;
        EnabledActions();
        progress.Value = 0;
        status.Text = T("Checking the installation manifest…", "正在核对安装清单…");
        try {
            var entry = Inventory.Load(item.Root);
            int changed = await Task.Run(() => entry.Check(uninstall,
                n => BeginInvoke(new Action(() => { progress.Value = n; }))));
            progress.Value = 100;
            if (uninstall) {
                item = null;
                if (erase) Forget(entry);
                status.Text = T("Uninstalled. Modified or missing files skipped: ",
                                "已卸载。跳过已改动或缺失的文件数为 ") + changed;
            } else {
                status.Text = T("Verification complete. Modified or missing files: ",
                                "校验完成。已改动或缺失的文件数为 ") + changed;
            }
        } catch (Exception) {
            status.Text = T("Some files could not be handled. Close Forge, check the location and retry.",
                            "部分文件无法处理。请关闭 Forge，检查目录后重试。");
        } finally {
            busy = false;
            EnabledActions();
        }
    }
}

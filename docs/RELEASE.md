# Forge release checklist / 发布检查表

## Ownership and destination / 归属与目标

- [ ] Verify the authenticated GitHub profile by account ID 126167075, login Zeruik and display name TechABJ. Recheck the exact target Zeruik/Forge-CAD and the local root, history, remotes and visibility before pushing.
- [ ] 核实为本人独立新项目，作者、安装元数据、About、品牌、README、LICENSE 和 NOTICE 使用 TechABJ 与用户授权的公开邮箱 zeruik@qq.com。保留第三方许可、来源与原作者。记录 AI 辅助，不伪造签名或共同贡献。
- [ ] Check for a matching repository before creation. Exclude every previously published or unrelated project. Never overwrite a pre-existing ref, transfer unrelated history, force-push or repurpose a namesake. If a rename is necessary, confirm the same root and commit ancestry before preferring a rename.
- [ ] 审计所有拟上传文件和完整 Git 历史。公开授权邮箱之外不暴露邮箱、机器路径、用户数据、日志、密钥或工作区文件。核查实际图片内容和打包清单。

## Evidence / 实测

- [ ] Match the Python package, GUI, CLI, docs, release tag, SBOM and installer versions.
- [ ] 核对依赖的官方来源、哈希、传递依赖和许可证。变更锁文件必须重新审查及验证。
- [ ] Install from the distribution into an empty directory. Exercise native buttons, edit, cancel, handle invalid inputs, recover from interrupted builds, open saved work and check light, dark and compact layouts.
- [ ] 重跑 Windows 和独立 Linux 基准及回归。以独立工具重新打开三套导出，记录真实环境和误差。分开报告 UI、几何、互操作性、仿真和硬件证据。
- [ ] Generate and compare release checksums. Verify the remote owner, commit, tag, asset list, sizes and content hashes after publication.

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

## Release decision / 发行放行表

**RC13 · HOLD / 暂缓发行** · Target `v0.2.0rc13` as a prerelease only. Recheck the tag and all drafts with the authorized owner. No RC13 artifacts or signatures are certified here. 须由授权账号复核标签和草稿，以下开发版验证不适用于新树。

- Expected names / 预期文件名：`Forge-0.2.0rc13-Setup-x64.exe`, `Forge-0.2.0rc13-Linux-x86_64.tar.gz`, `forge_cad-0.2.0rc13-py3-none-any.whl`, `SHA256SUMS`.
- [663ecbc9eb1e421696f735067a2b17f94502d70b](https://github.com/Zeruik/Forge-CAD/actions/runs/53236153101) · `0.2.0.dev18+f1912.2` · Windows and Ubuntu passed on the unsigned development commit. No retained Actions artifacts. 旧开发提交两端通过，未留存 Actions 制品。
- Run the read-only version gate before either build. For Windows reproducibility use the reviewed compiler archive described in [Verification](Verification.md). 默认 Windows CI 构建不能替代固定编译器的双构建核对。

[01ce819b8dccf8c53034150f3f333df4dd5a0b5e](https://github.com/Zeruik/Forge-CAD/actions/runs/53174734639) · `0.2.0.dev18+f1912.2` · **Development only / 仅开发版**. Windows and Ubuntu passed. No artifacts retained. These results cover only this commit. 两端通过仅限该提交，未留存制品。保留此前失败记录 [53170976923](https://github.com/Zeruik/Forge-CAD/actions/runs/53170976923) 和 [53172504782](https://github.com/Zeruik/Forge-CAD/actions/runs/53172504782)。

| Gate / 关卡 | Evidence required before marking complete / 放行证据 |
| --- | --- |
| ☐ Channel / 渠道 | Keep [0.1.0](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.1.0) as the existing desktop preview and [RC12](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12) as a prerelease. Use a fresh `X.Y.ZrcN` prerelease or separately approved `X.Y.Z` stable version. 保留旧标签和附件，开发包不得改名发行，RC 不更新稳定渠道。 |
| ☐ Identity / 身份 | Verify the authorized publisher above, exact commit, tree and unused `v<version>` tag. Check commit, tag and binary signatures separately. Provenance does not replace a signature. 核对发布身份及签名要求，未签名须明确披露，构建来源证明不能代替个人或代码签名。 |
| ☐ Build / 构建 | Read `V` from `pyproject.toml`. Run `python -IB packaging/version_gate.py` without sync. Compare two clean builds of `Forge-{V}-Setup-x64.exe`, `Forge-{V}-Linux-x86_64.tar.gz` and `forge_cad-{V}-py3-none-any.whl`. 核对包内完整版本和文档，比较两次未签名构建，记录最终分发字节数和 SHA-256，生成对应的 `SHA256SUMS`。 |
| ☐ Acceptance / 实包 | Require CI for the exact final SHA and both final packages. Record installed GUI and CLI, side-by-side rollback, original and new file digests. 验证旧档、恢复槽及用户文件保全。离屏、缓存安装不能证明实体屏、真实断网或断电恢复。ARM64 与旧 Studio 共存另列。 |
| ☐ Audit / 审核 | Reconcile locked components, SBOM, NOTICE and licenses with shipped files. Rebuild after documentation edits because both platforms bundle the guides. Review the tag tree, archives, images and metadata for private content. 两端均内嵌指南，文档改动后须重新构建。核查中英指南、截图、依赖授权及隐私，不扩大本地评估许可。 |
| ☐ Draft / 草稿 | With existing authorization only, consider attaching verified files to a draft for the exact tag and commit. Read back all draft assets and compare names, sizes and hashes before publication. 仅使用已有权限，不改不可变设置。草稿与公开下载分开验收。 |
| ☐ Public verification / 公开复核 | After authorized publication, anonymously fetch each asset and both generated source archives. Check asset hashes and compare extracted sources with the reviewed export. 核对发布者、标签指向与渠道。出现差异即暂停推广，保留证据，不覆盖旧附件。 |

[Release assets](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases) · Up to 1,000 per release, each under 2 GiB. GitHub lists no total release size or bandwidth limit. 每次发行至多 1,000 个附件，每个小于 2 GiB，未设发行总大小和带宽上限。[Standard hosted runners](https://docs.github.com/en/billing/concepts/product-billing/github-actions) are free for public repositories. Release attachments are separate from Actions artifact and Packages storage. 公仓标准托管运行器免费，发行附件与 Actions 制品及 Packages 存储分开核算。

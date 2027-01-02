# Forge

**Offline parametric CAD for brackets, enclosures and fixtures** · 0.2.0.dev18+f1912.2 · [简体中文](README.zh-CN.md)

**[Before changing versions](docs/Switching.md)** · Save each ordinary history to a new .forge file. RC12 and dev16 share older recovery. Open the copy privately before retiring either installation.

Describe a part in English or Chinese, review the dimensions, then build it. Click a dimension in the 3D view to edit it. Every accepted revision has a solid, a re-read STEP, a checked STL and a receipt you can keep.

**Development source only.** [CI for 01ce819](https://github.com/Zeruik/Forge-CAD/actions/runs/53174734639) passed on Windows x64 and Ubuntu x86-64. The run retained no installers. For downloads, choose the [0.1.0 desktop preview](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.1.0) or the [RC12 prerelease](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12). Neither includes paired channels.

**Unreleased development build.** [Edit two angled channels](docs/Paired.md) on a dimensioned plate with twin ports. Keep separate originals. RC12 and v15 cannot read a v16 history, even with the paired revision in redo.

**[0.2.0rc12 release candidate](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.2.0rc12).** [Feature editing and recovery](docs/Features.md) · [Formula dimensions](docs/Graph.md). Downloads and installer filenames below refer to the published 0.1.0.

RC12 · [Cable box and change impact](docs/Routing.md). Preview which cuts move when a rim changes, choose a segment when splitting, and inspect the equations before keeping the revision. One blind channel can have square or round ends horizontally, or round ends vertically. RC11 reads through v11 and rejects histories containing v12 or v13 even in redo. Close the other editor and keep separate full JSON originals for v8–v13. Open Copy is in memory until saved. Undo cannot downgrade history. ZIP, STEP and STL omit it. RC12 feature recovery is separate. Its ordinary workbench shares recovery with dev16. Unsigned local evaluation preview.

![Impact / 变更影响](docs/images/impact-en.png)

RC11 · [New cable box](docs/Routing.md). Edit linked circles, a through window and a square-ended blind channel beside the storage pocket. Open copy works in memory. Save v8–v11 originals separately as full JSON before switching editors. RC10 reads up to v9. Undo retains redo and cannot downgrade a file. ZIP, STEP and STL omit the timeline. RC11 has its own recovery slot.

![Cable box / 理线盒](docs/images/cable-box.png)

RC10 · [Constrain a two-slot plate](docs/Sketch.md). Set the width and symmetry, split a rim, choose which segment inherits the equations and merge it again. Keep the original RC9 JSON. RC9 rejects v9 history even after undo.

![Notch preview / 拆边预览](docs/images/sketch-splice.png)

RC9 · [Move a slot and its hole row together](docs/Features.md#transfer-the-opening-and-the-hole-row-together--同步移动开口与孔阵列). Preview the final layout and undo both changes in one step. Keep your full RC7/8 JSON. Neither version can reopen v7/v8 history, even after undo.

![Joint edit / 联合编辑](docs/images/transfer.png)

RC8 · [Edit the two-access fixture](docs/Features.md) or the six-sided locating plate. Check the solid preview before committing. Keep a separate RC7 backup. RC7 cannot read v5/v6 histories.

![Orthogonal sketch / 正交草图](docs/images/outline.png)

RC7 links hole sizes across features and locates conflicts before rebuilding. Open the [alignment plate](examples/alignment.features.json) in Feature editor. Link cut2 to cut1 and enter 8 mm in the shared diameter field. Save full JSON history and close the other editor before switching. RC6 and RC7 can share a v4 recovery slot.

![Forge displaying a verified L bracket with editable dimensions and the construction tree](docs/images/bracket-en.png)

[Download 0.1.0](https://github.com/Zeruik/Forge-CAD/releases/tag/v0.1.0) · [Windows](docs/Windows.md) · [Linux](docs/Linux.md) · [Walkthrough](docs/Guide.md) · [Measurements](docs/Verification.md)

## First model

1. Start **Forge**. The first build loads the CAD libraries. Wait for **Solid verified**.
2. Enter `Design an L-shaped bracket, length 11 cm, hole pitch 72 mm and Ø8 holes`. Click **Review** and check the proposed dimensions before **Approve & build**.
3. Select the length tag or enter `115 mm` in **Parameters**. Click **Rebuild model**. Inspect **Checks** for bores, volumes, clearances and file readback.
4. Use **Ctrl+S** for an editable project or **Export → Verified bundle** for the project, STEP, STL and a JSON receipt. A ZIP includes retained history, even undone edits.

The offline planner uses a small, deterministic grammar. The built-in parts are an L bracket with two bores per plate, an open enclosure with four bosses and a fixed locating fixture with six bores. For the current part, try `Increase width by 5 mm`. Naming a new part starts from its defaults. Unsupported wording and conflicting dimensions produce a reviewable error.

## Install the 0.1.0 desktop preview

- **Windows x64** · Verify `Forge-0.1.0-Setup-x64.exe` against the release checksums and run it as an ordinary user. Choose a fresh local directory. The installer downloads and checks about 145 MB from Python.org and PyPI, or uses a prepared offline cache. Portable mode and current-user integration are optional. See [Windows setup](docs/Windows.md).
- **Linux x86-64** · Extract `Forge-0.1.0-Linux-x86_64.tar.gz`. Prepare the four locked wheels on a compatible connected machine. The user installer runs offline with CPython 3.12 and glibc 2.34+. See [Linux setup](docs/Linux.md).
- **From source** · Use a fresh CPython 3.12 virtual environment on x86-64. Install the locked binaries, then run the workbench or CLI from the repository root. Use a CJK font for Chinese text.

```sh
python -m pip install --only-binary=:all: --require-hashes -r requirements.lock
python -m forge gui --private
python -m forge plan "bracket, length 110 mm, width 60 mm" -o proposal.json
python -m forge build proposal.json -o bracket.zip
python -m forge check bracket.zip
```

Inspect the proposal before the build command. Choose unused output names. The final command checks archive integrity. The build itself performs the geometry and file readback checks. The release is unsigned.

## What is verified

The modeling worker uses Open CASCADE through OCP. The application owns the part schema, constraint checks, planning and approval steps, revision history, job handling, CPU viewer and evidence format. It can work without a network, GPU, model account or API key after installation.

A valid result here means the measured geometry passed specific checks. The preview includes no structural simulation, load qualification, machine control or physical testing. The fixture has fixed jaws. Editing an arbitrary imported STEP or STL, general sketches, assemblies and arbitrary external plugins are outside this release.

- [Usage, keyboard controls and recovery](docs/Guide.md)
- [Geometry, faults, workflows and platform coverage](docs/Verification.md)
- [Architecture](docs/Architecture.md) · [Rendering](docs/Rendering.md) · [Local data](docs/Privacy.md) · [Changes](CHANGELOG.md)

**Forge by TechABJ** · [zeruik@qq.com](mailto:zeruik@qq.com) · Developed with AI assistance. The original work is provided for local evaluation under [LICENSE](LICENSE). [NOTICE](NOTICE) and the [software inventory](sbom.cdx.json) cover separate third-party components.

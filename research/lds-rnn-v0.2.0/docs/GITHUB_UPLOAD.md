# Publish this project as a public GitHub repository

## Before publishing

1. Review `LICENSE_STATUS.md`. No license has been assigned. Confirm redistribution rights for notebooks, checkpoints, code and data before public release.
2. Review `docs/SCIENTIFIC_STATUS.md` so the README does not overstate the holdout or OV-neuron evidence.
3. Run `python run.py validate --hashes`.
4. Check the archive size and repository contents. The included model files are below GitHub's 100 MB single-file hard limit in this bundle; Git LFS is not required for the current files.

## Upload using GitHub CLI

From the repository root:

```bash
git init -b main
git add .
git status
git commit -m "Initial release: consolidate LDS-EI-RNN experiments"
gh repo create lds-ei-rnn-research --public --source . --remote origin --push
```

If the repository already exists on GitHub, add its remote and push:

```bash
git remote add origin https://github.com/<YOUR_ACCOUNT>/lds-ei-rnn-research.git
git push -u origin main
```

## Upload through the GitHub website

Create a new public repository, then use GitHub Desktop or Git to push this folder. For a repository containing multiple notebooks, weights and data files, Git is more reliable than uploading files one by one through the web interface.

## Recommended first release

Tag the initial consolidated snapshot only after confirming license and ownership:

```bash
git tag -a v0.1.0 -m "Consolidated historical experiment archive"
git push origin v0.1.0
```

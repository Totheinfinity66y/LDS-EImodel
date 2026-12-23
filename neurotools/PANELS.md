# Independent paper panels

Run from neurotools. See API.md for FastMCP. Paper downloads stay local. None of the source PDFs, figures, checkpoints or trial data is redistributed. Only use trusted pinned checkouts with the offline replay scripts.

## Mechanically separate provenance

- publication means a replot of published marks. It can audit plotting semantics and cannot validate inference on raw trials. Xie 2A onset positions estimated from partially occluded marker arcs are approximate. Sussillo 3 is a display projection. Mastrogiuseppe 2C alignment is encoded grayscale contrast. Do not interpret these as recovered latent state, exact correlation matrices or individual firing rates.
- author replay means pinned source/weights. Seed 42 is a reproducible realization. It need not coincide with the published seed. Beiran 3H retains the upstream covariance warning and should be treated as a qualitative replay. Dubreuil 3h uses the public fixed first stimulus and separates the 30 Hz sensitivity case. See run.json for 3e and 4c caveats.
- independent simulations and LDS transfers have separate folders. Probe3 adds off-task input. Harmonic4 imposes an item basis. Neither supplies animal-trial sampling uncertainty.
- Schematic diagrams are kept only as private reference crops. A diagram may have been authored with plotting software. No claim about a hand-drawing process follows from the caption.

## Offline calls

Use Python 3.11+ with the papers extra. Place the files named below in a private refs directory. Use the URLs in examples/panel_crops.py. For Bondanelli 1 vector paths only use the separate arXiv PDF 1811.07592. The published Fig 2 is different. Each command writes independent files.

```bash
python -m lds_tools.xie_panels refs/Xie.pdf runs/panels/01_Xie/publication
python examples/publication_panels.py refs runs/panels
python examples/bond_publication.py refs/bond_arxiv.pdf runs/panels/05_Bondanelli/publication
python -m lds_tools.bondanelli_panels runs/panels/05_Bondanelli/reference
python examples/panel_crops.py refs runs/panels/00_Original
python examples/dub_panels.py /path/to/populations_paper_code runs/panels/06_Dubreuil
python examples/population_panels.py runs/panels/06_Dubreuil
python examples/beiran_panels.py
```

The last command reads runs/panels/_sources/0, the pinned low-rank2020 checkout listed in examples/sources.json. The plot wrapper changes axes positions, tick formatting and file export. The simulation code remains upstream. In ABCD, EFGH, IJKL the first output is the loading panel, B and B1 are the overlap matrix and mode inset. Use C1 and D for C/D and K/L. For G/H use D and F from EFGH. File names follow the scripts, whose internal figure numbering differs from publication.

examples/lds_transfers.py is a batch visualization of archived runs/audit inputs with final.json mapping each model to its analyze_fixed_points directory. It plots trial-averaged temporal SD fractions, the SVD of the learned update only, verified fixed points, and the response to scaling a recorded GO input. The phase-space views use the model's own PC and input axes. These do not imply flip-flop task transitions. To use the other transfers on your own data use paper_panels directly.

The connectivity/input_A and input_B subfolders apply the layout of Dubreuil 4a to the separately trained 4b network. Each uses the corresponding stimulus vector, the two recurrent loading vectors and readout. All seven features enter the original mixture fit. The two covariance plots within one input use the same symmetric scale and all six unthresholded sample covariances. These are applications to the archived weights, not a claim to recover the illustrative scatter from the paper.

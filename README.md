# Parcel Scan Rescue

A second-pass scanner for Code 128 parcel labels. It first tries ZXing on the original photo. If that fails, it proposes barcode regions, tries to straighten them, improves contrast, and retries the same decoder. If it cannot decode a single unambiguous ID, it asks for another photo rather than inventing one.

![Demonstration: a tilted mock label fails the first pass and decodes after rescue](examples/preview.png)

## Run the demo

Use Python 3.12. Unzip the download or clone the repository, then open a terminal in this folder.

```bash
python -m venv .venv
# macOS / Linux
source .venv/bin/activate
# Windows PowerShell instead: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open [127.0.0.1:5000](http://127.0.0.1:5000) and try **Clean scan**, **Rescue example** and **Unreadable label**. The UI shows the first-pass or rescue result, processing time and the image used by the successful retry. It accepts JPG and PNG, up to 8 MB and 16 megapixels. Keep this local demo private and use mock labels only. Photos are processed in memory and not saved by the app.

## Results: 120 synthetic test images

20 images per condition. The development seed range, which also supplied the demo images, was separate from this benchmark. Both arms use the same ZXing Code 128 decoder and receive the same test images. The pipeline includes the original scan and only retries when it gets no result.

| Condition | ZXing alone | With rescue | Wrong IDs with rescue |
| --- | ---: | ---: | ---: |
| Clean | 20/20 | 20/20 | 0 |
| Perspective distortion | 11/20 | 19/20 | 0 |
| Low contrast | 0/20 | 4/20 | 0 |
| Glare | 10/20 | 14/20 | 0 |
| Blur | 3/20 | 3/20 | 0 |
| Occluded | 0/20 | 0/20 | 0 |
| **Total** | **44/120** | **60/120** | **0** |

The retry recovered **16 of 76** first-pass failures. On this cloud CPU run, median time rose from **1.4 ms to 29.3 ms**, and p95 from **2.3 ms to 46.8 ms**. These times exclude file upload, image loading, and presentation. See [per-image data](reports/results.csv) and [raw summary](reports/summary.txt).

**What this does not establish.** These are generated images, not a field test or a claim about warehouse scanners. One label style and one symbology are supported in this demo. No wrong IDs on 120 images does not establish a zero error rate, and a decodable barcode does not prove it belongs to the intended parcel. The pipeline did not improve blur on this test and did not recover the covered codes. A follow-up should test independently printed mock labels photographed on multiple phones under natural lighting, and compare with a clean manual rescan.

## External camera-image pilot

The unchanged v1 scanner was tested on four images from [Dynamsoft’s challenging-images dataset](https://github.com/Dynamsoft/datasets-from-dynamsoft/tree/main/challenging-images) containing one annotated Code 128-family value. Travel and healthcare images were excluded. Some included photos depict other barcode formats, which this app ignores.

Both methods matched the payload in **three of four** images, including one GS1-128 case whose annotation starts with a literal `{GS}` marker. ZXing reports that leading marker as symbology identifier `]C1` rather than as part of the returned string. On strict text equality both methods scored **two of four**; the remaining image was a no-read for both. The retry added **zero recoveries** in this subset. This small comparison is not evidence of a general accuracy gain on real parcel photos. See [the per-image pilot](reports/external-photo-pilot.csv).

To reproduce, download the four named images and `annotations.json` from the source into one folder and run `python external_photo_pilot.py path/to/challenging-images`. The third-party images and decoded payloads are not included here. The included print-test PDF provides two mock IDs for a separate, user-captured phone test.

## Phone photos of a screen

I also ran four unedited phone photos of the same on-screen mock Code 128 label (`TEST-A-275184`) through both ZXing alone and the v1 upload form. The sample numbers are the order the photos were supplied.

| Photo | ZXing alone | With rescue |
| --- | --- | --- |
| 1 | No read | Correct on retry |
| 2 | No read | No read |
| 3 | No read | Correct on retry |
| 4 | Correct | Correct on first pass |
| **Total** | **1/4** | **3/4** |

There were no wrong IDs in this session. This is a small phone-capture check of one label displayed on a screen, not a printed-label or warehouse validation. See [the result CSV](reports/phone-screen-pilot.csv). The submitted photos stay private and are not included.

## Reproduce

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python benchmark.py --seed 50000 --count 20 --out reports/reproduced.csv
```

- **scanner.py**: straight-through decode, edge-based region proposals, deskewing, contrast adjustments and conflict handling.
- **fixtures.py / benchmark.py**: reproducible synthetic labels and baseline comparison.
- **app.py / templates/**: local demo, preset scenes, upload and side-by-side scan output.
- **tests/**: clean read, abstention, multiple visible IDs, blank input, examples and upload handling.

Built with Python, OpenCV, ZXing and Flask. No trained model was needed for this first pass.

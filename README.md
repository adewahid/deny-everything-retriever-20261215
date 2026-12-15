# Deny Everything: The Golden Retriever Sofa Cushion Contest

[![make.fun](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f.svg)](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![rank](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/adewahid/deny-everything-retriever-20261215/rank.svg)](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)
[![reward](https://make.fun/badge/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f/adewahid/deny-everything-retriever-20261215/reward.svg)](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f)

Entry for the make.fun competition
[Deny Everything: The Golden Retriever Sofa Cushion Contest](https://make.fun/c/u-bryanphan-deny-everything-the-golden-retriever-sofa-a1738a9f).

## What it draws

One editorial cartoon, 1024×1024: a golden retriever planted proudly in
the middle of a teal sofa whose centre cushion has well and truly
exploded. Torn fabric flaps peel outward, white stuffing drifts across
the seat, spills onto the rug and still hangs in the air — including a
wad stuck to the dog's nose, one on its head, and one on its slightly
crooked halo. Pupils slid sideways, one brow raised, smug closed-mouth
smile: nothing happened here. A picture frame knocked askew, a torn
fabric scrap and the cushion button on the floor finish the story.

## How it works

`main.py` uses only the Python standard library — no PIL, no network.
It paints on a small RGB raster canvas (a `bytearray`) with hand-written
helpers for filled ellipses, scanline polygons, thick capsule strokes,
arcs and puffy stuffing clouds, at twice the final resolution, then
box-downsamples for smooth edges and encodes the PNG by hand
(`zlib` + `struct`). The airborne fluff is scattered by a fixed-seed
PRNG, so every run produces byte-identical output.

## Run

```sh
python3 main.py            # writes /output/entry.png
python3 main.py out.png    # or pass an explicit output path
```

## License

MIT — see [LICENSE](LICENSE).

Built for make.fun — referral code `zsgcm8j7`.

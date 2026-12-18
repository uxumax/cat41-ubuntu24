# firmware

The only file kept here is `images/preloader_cci_k57pv1.bin` — an auxiliary preloader from the 1.021.01 stock archive, required for loading DA with `mtkclient`:

```sh
python -u /work/mtk.py printgpt --preloader /fw/preloader_cci_k57pv1.bin --debugmode
```

In the `mtkbase` container, `firmware/images` is mounted as `/fw`. The `s41.7z` archive itself, its extracted images, and comparison reports were removed as research artifacts: the package belongs to another device and is not suitable for flashing. See `../docs/bootloader.md` and `../docs/history.md` for details and limitations.

# Anki Buddy

An Anki add-on. While you review cards:

- **Doing well** (5 Good/Easy answers in a row): a two-frame clapping animation alternates while it floats up and fades out from a corner of the screen.
- **Struggling** (half of the last 12 _review_ cards answered Again): a support message appears and fades out from a corner in the screen.

The overlay is click-through and never takes focus, so it doesn't interrupt your studying. \
Everything is configurable in the add-on's config, and Tools → Anki Buddy → Quiet mode turns off popups. See "Customization" below for more details.

## Installation (macOS)

Built and tested against **Anki 26.09** (Python 3.13.15, Qt 6.11.4).

1. On the Github repository, click **Code → Download ZIP**. Unzip the downloaded file and note the installation path.
2. Open Anki, then **Tools → Add-ons → Install from file** and choose `anki_buddy.ankiaddon` from whatever path you installed it to.
3. Restart Anki.
4. You can select **Tools → Anki Buddy → Preview the clap** and **Preview an encouraging message** to test before using.

## Customization

To change and personalize settings: Tools → Add-ons → select Anki Buddy → **Config**. Everything can be configured, from the clapping animation to the support messages. When you open the config in the Tools bar, there will be more detailed instructions about each configurable value and how you can customize it. 

To personalize the clapping animation, see `config.md` for the `animation_pairs` / `active_pairs` keys and an example.

Image requirements:

- Two images with a transparent background, roughly the same size. One should display the subject with hands apart, and one should display the subject with hands together.
- PNG format.

## Development

```
python3 -m unittest discover -s tests -t .      # unit tests
python3 tools/build.py                          # writes dist/anki_buddy.ankiaddon
python3 tools/make_placeholder_frames.py        # regenerate the placeholder frames
pip install PyQt6 && QT_QPA_PLATFORM=offscreen python3 tools/check_overlay_offscreen.py
```

\
This project is open source; it can be viewed and forked at https://github.com/siarasmall/anki_buddy.

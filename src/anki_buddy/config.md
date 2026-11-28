## Anki Buddy settings

If a value is missing or invalid, Anki Buddy uses its built-in default instead. Values outside their allowed range are thresholded to the nearest limit. Your changes take effect as soon as you save the configuration file.

### On/off

| Key | Default | What it does |
|---|---|---|
| `enabled` | `true` | Turns the whole add-on on or off. |
| `quiet_mode` | `false` | Hides all popups but keeps tracking your answers. You can also switch this from **Tools → Anki Buddy → Quiet mode**. |
| `celebrate_enabled` | `true` | Shows the clapping animation when you're on a streak. |
| `support_enabled` | `true` | Shows an encouraging message when you're struggling. |

### Celebration (doing well)

| Key | Default | Range | What it does |
|---|---|---|---|
| `celebrate_streak` | `5` | 1–200 | How many Good/Easy answers in a row trigger a celebration. Any card type counts. |
| `celebrate_cooldown_minutes` | `5` | 0–240 | The shortest time in minutes between two celebrations. |

### Support message (struggling)

| Key | Default | Range | What it does |
|---|---|---|---|
| `support_window` | `12` | 3–100 | How many recent **review** cards to look at. New and learning cards are ignored, because missing those is normal. |
| `support_again_ratio` | `0.5` | 0.1–1.0 | The percent (/ 1.0) of those cards answered **Again** that triggers a message.
| `support_cooldown_minutes` | `30` | 0–480 | The shortest time between two support messages. |
| `support_messages` | `["You got this!", "Slay"]` | | The messages to pick from at random. The same message is never shown twice in a row. |

### Overlay position and size

| Key | Default | Range | What it does |
|---|---|---|---|
| `overlay_corner` | `"bottom_right"` | | The corner where support messages appear: `bottom_right`, `bottom_left`, `top_right` or `top_left`. The celebration always floats up from a randomly chosen bottom corner. |
| `overlay_margin_px` | `24` | 0–500 | The gap between the overlay and the edge of the screen. |
| `overlay_size_px` | `200` | 60–800 | The size of the celebration images. |

### Timing

| Key | Default | Range | What it does |
|---|---|---|---|
| `animation_duration_ms` | `3000` | 500–30000 | How long, in milliseconds, the celebration lasts. |
| `animation_frame_interval_ms` | `150` | 50–2000 | How often, in milliseconds, the two images swap. Lower values make faster clapping. |
| `animation_float_px` | `220` | 40–800 | How far, in pixels, the celebration floats upward. |
| `message_duration_ms` | `6000` | 1000–60000 | How long, in milliseconds, a support message stays on screen. |

### Your own images: `animation_pairs` and `active_pairs`

`animation_pairs` is a list of named image pairs. Each pair has:

- `name`: any unique label.
- `frame_a`: an image with arms or paws apart.
- `frame_b`: an image with them together.

Use PNGs with a transparent background, both roughly the same size. A path can be relative to the add-on folder or absolute.

`active_pairs` lists the pair names to choose from. Leave it as the default empty list `[]` to use every pair. Each celebration picks one pair at random and avoids repeating the last one.

Example:

```json
"animation_pairs": [
  { "name": "cat", "frame_a": "assets/anki_buddy_a.png", "frame_b": "assets/anki_buddy_b.png" },
  { "name": "me",  "frame_a": "user_files/me_apart.png", "frame_b": "user_files/me_together.png" }
],
"active_pairs": ["cat", "me"]
```

Put your own images in the add-on's `user_files` folder (**Tools → Add-ons → Anki Buddy → View Files**, then create the folder if it isn't there). Anki keeps that folder when the add-on is updated; anything else in the add-on folder may be replaced.

If no pair in `animation_pairs` is valid, the built-in cat is used. To check a new pair, use **Tools → Anki Buddy → Preview the clap**. If an image can't be loaded, it tells you which file is the problem.

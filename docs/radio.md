# Local team radio

During a Race or Sprint, press **T** to open the radio panel. Press **M** to cycle drivers. Press **Enter** to play the most recent visible clip if it has audio. Nothing plays automatically. The panel reads a file on first use and never fetches recordings or signs in.

## Try a historical session

Install the optional library in the same environment as Race Replay. Use the playback extra if you want audio.

```sh
python -m pip install 'f1radio[playback]>=1.2,<2'
f1radio info --session-key 11291
f1radio export --session-key 11291 --spoiler-free -o canada-radio.json
F1RADIO_FILE="$PWD/canada-radio.json" python main.py --viewer --year 2026 --round 5 --offline-cache
```

The first two f1radio commands use historical OpenF1 metadata. No audio is downloaded. The viewer example needs the [complete Canadian GP cache](offline-cache.md). On Windows PowerShell, set `$env:F1RADIO_FILE = (Resolve-Path .\\canada-radio.json).Path` before launching the viewer.

For recordings you have permission to download, use the Python API to choose individual clips and keep the paths on this computer.

```python
import f1radio

session = f1radio.load_by_key(11291, spoiler_free=True)
# With permission, choose a clip and call its download() method.
session.export_json("canada-radio.json", portable=False)
```

## Use your own markers

A local file also works without OpenF1, even when a session has no published recordings. Use the exact replay year, event name and session type. Set each date to the real UTC time or include its time zone offset. Here is a fictional example.

```json
{
  "year": 2026,
  "race": "Example Grand Prix",
  "session_type": "Race",
  "clips": [
    {"driver": "ABC", "date": "2026-06-01T13:05:03Z", "lap": 3},
    {"driver": "XYZ", "date": "2026-06-01T13:05:20Z", "local_path": "my-clip.mp3"}
  ]
}
```

Keep your own MP3s next to the JSON file or in a subdirectory. Missing audio gives a silent marker. Check a file offline with `f1radio timeline canada-radio.json`.

The panel shows up to five markers through the current replay time. It compares absolute clip dates with the first frame's UTC time and the replay clock, so rewinding hides later clips. Old frame caches are rebuilt when a radio file is configured. A missing time origin or a mismatched event prevents display. Provider timestamps can differ from the moment someone spoke. The list only covers the supplied clips.

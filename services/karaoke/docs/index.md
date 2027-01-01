# karaoke

Private Chinese karaoke and singing practice: <https://karaoke.lab.blacklotus89898.ca>, on the home
network or over WireGuard only. It is [Nightingale](https://nightingale.cafe/docs/) 1.5.0.

## How it runs

Browser → gateway (HTTPS, authentik login) → one Nightingale pod on `k3s-worker-01`, CPU only.
Nightingale has no login of its own.

| Data | Where |
|---|---|
| Songs | media share, `karaoke/songs/<jay-chou, mandarin, cantonese, other>` |
| Analysis results, edited lyrics | media share, `karaoke/cache` |
| Models, Python tools | media share, `karaoke/models`, `karaoke/vendor`, `karaoke/uv-cache` |
| Song database, settings, scores | volume `karaoke-data` on the worker |

## First setup (once)

1. Open the page and sign in. In the setup screen keep the separate cache folders (`/media/...`):
   the worker's own disk is small. The download is several GB.
2. Settings → Playback → **Romanize lyrics**: on. Pinyin with tone marks shows above the characters.
3. Settings → General → **Mic latency**: run the beep test with your microphone.

## Add songs

Only files you own: bought without copy protection (iTunes Store `.m4a`, Qobuz) or ripped from your
CDs. Spotify, Apple Music and YouTube streams can't be used.

```powershell
tools\karaoke\add-songs.ps1 "$HOME\Downloads\晴天.m4a"                        # into jay-chou
tools\karaoke\add-songs.ps1 "$HOME\Music\Faye" -Collection mandarin          # a whole folder
```

Formats: mp3, flac, ogg, opus, wav, m4a, aac, wma, aiff; video: mp4, mkv, avi, webm, mov, m4v.
Copy-protected files (`.m4p`) don't work.

Then in Nightingale: rescan, set the song's language to **Chinese**, and analyse one song at a time.

## Correct the lyrics

- Nightingale does not convert Simplified to Traditional. For Traditional text, put a timed `.lrc`
  with the same name next to the song, or use **Edit lyrics** on an analysed song.
- Wrong pinyin: write `{字|pinyin}` in the lyrics, for example `{重|chóng}`.

## Practise

Guide vocals: `G`, volume `+` / `-`. Key and tempo: the song's details, after analysis.

Nightingale can't record a performance or repeat a section. Record with Audacity on the desktop; for a
difficult line, use the jump to the previous lyric line.

## Operations

```bash
kubectl -n argocd get app karaoke
kubectl -n karaoke get pods,pvc
kubectl -n karaoke logs deploy/karaoke
kubectl -n karaoke exec deploy/karaoke -- du -sh /media/cache /media/models /media/vendor /media/uv-cache /data
```

- **Update:** read the [release notes](https://github.com/rzru/nightingale/releases), copy `songs.db`
  first, then set the new tag and digest (two places in `deployment.yaml`) in a PR. Some releases ask
  you to run setup again.
- **Roll back:** revert that PR. If the new version changed the database, put the copy back.
- **Backup:** none yet. Songs and analysis results are on the media share only; the volume is on the
  worker only.
- **Limits:** 6 CPU cores and 10 GiB for an analysis. `OOMKilled` means a smaller Whisper model is needed.

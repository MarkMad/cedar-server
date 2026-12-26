<p align="center">
  <img src="docs/img/icon.png" width="96" alt="Cedar">
</p>

<h1 align="center">cedar-server</h1>

<p align="center">
  Your own read-aloud server for the <a href="https://cedarreadaloud.com"><b>Cedar</b></a> app.<br>
  PDFs, EPUBs, articles and pasted text, read in natural neural voices with every word lit as it's spoken —<br>
  and the whole library living on a machine you own.
</p>

<p align="center">
  <a href="https://github.com/mlevinmail/cedar-server/actions/workflows/ci.yml"><img src="https://github.com/mlevinmail/cedar-server/actions/workflows/ci.yml/badge.svg" alt="ci"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-2ea44f" alt="MIT license"></a>
  <img src="https://img.shields.io/badge/runs%20on-Docker-2496ED?logo=docker&logoColor=white" alt="Runs on Docker">
  <img src="https://img.shields.io/badge/voices-Kokoro-DE913A" alt="Kokoro voices">
</p>

<p align="center">
  <a href="#install"><b>Install</b></a> ·
  <a href="#security">Security</a> ·
  <a href="#configuration">Configuration</a> ·
  <a href="#optional-the-book-store-public-domain-classics">Book store</a> ·
  <a href="#api">API</a> ·
  <a href="#development">Development</a>
</p>

<p align="center">
  <img src="docs/img/reader.webp" width="30%" alt="The reader: the sentence is tinted and the spoken word is lit">
  &nbsp;
  <img src="docs/img/pdf.webp" width="30%" alt="A PDF read aloud on its original pages">
  &nbsp;
  <img src="docs/img/voices.webp" width="30%" alt="Choosing a voice">
</p>

One owner, one key, any number of devices. There are no accounts to create:
every device you give the same address and key to sees the same library,
reading positions, bookmarks and highlights.

**Get the app:** [iPhone & iPad](https://apps.apple.com/app/id6795001323) ·
[Android](https://play.google.com/store/apps/details?id=com.levinlabs.cadenceApp)

## Install

**Snapdragon / Windows on Arm:** use the [WSL 2 and native ARM64 guide](docs/windows-arm64.md).
The ARM64 Compose profile runs Cedar and Kokoro on the CPU without x86 emulation, and
Pocket TTS voices are available there as an opt-in.

A few minutes, most of it download time. You need
[Docker](https://docs.docker.com/get-docker/) and a machine that stays on — a
Mac with Apple Silicon, a Linux box, a NAS that runs containers. A GPU is
optional.

### 1 · Start the server

```bash
git clone https://github.com/MarkMad/cedar-server.git
cd cedar-server
docker compose up -d
```

The first run builds the image and pulls the Kokoro voice engine (~2 GB).
When it is up, `http://localhost:8000` on that machine — or its network
address from any other device — shows this:

<p align="center">
  <img src="docs/img/status-page.webp" width="640" alt="The status page: cedar-server is running, with the three pairing steps">
</p>

### 2 · Copy your owner key

```bash
docker compose logs cedar
```

```text
================================================================
  A new owner key was generated. Enter it in the Cedar app
  (Use your own server) together with this server's address:

      k3Vw…your 32-character key…Qm8

  It is saved in /data/cedar.key — keep it private.
================================================================
```

That key is the only lock on your library. Scrolled away, or the container was
recreated? `docker compose exec -u cedar cedar cat /data/cedar.key`

### 3 · Find the server's address

It is `http://<the machine's IP>:8000` — for example `http://192.168.1.20:8000`.
Not `localhost`: your phone has to find the machine on your Wi-Fi.

| On the server | Command |
|---|---|
| macOS | `ipconfig getifaddr en0` |
| Linux | `hostname -I` |
| Windows | `ipconfig` → *IPv4 Address* |

### 4 · Pair the app

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/img/pair-1-welcome.webp" width="240" alt="Welcome screen with the own-server link ringed"></td>
    <td align="center" width="33%"><img src="docs/img/pair-2-connect.webp" width="240" alt="Use your own server: address and owner key"></td>
    <td align="center" width="33%"><img src="docs/img/pair-3-paired.webp" width="240" alt="Profile showing the paired self-hosted server"></td>
  </tr>
  <tr>
    <td valign="top"><b>a.</b> On the welcome screen, tap <b>Have your own Cedar server? Connect to it</b>. Already signed in? It is <b>Use your own server</b> in the Profile tab.</td>
    <td valign="top"><b>b.</b> Enter the address from step 3 and the key from step 2, then <b>Connect</b>.</td>
    <td valign="top"><b>c.</b> Done. Profile shows your server as <b>Self-hosted</b>. Repeat a–b on every device you want in the same library.</td>
  </tr>
</table>

**Next:** fill the Classics tab with free books —
[one command](#optional-the-book-store-public-domain-classics).

### Not connecting?

- **The phone and the server must be on the same network** (or a VPN, below).
  Open the address in the phone's browser: you should see the status page
  from step 1.
- **Use the machine's IP, with `http://` and `:8000`.** `localhost` only works
  on the server itself.
- **Wrong key?** Copy it again with the `cat` command in step 2.
- **A firewall on the server** has to allow incoming TCP 8000.

### Optional: Pocket TTS voices

On a CPU-only server, you can add four English Pocket TTS voices while keeping
Kokoro available for other languages. From the repository directory, run:

```bash
docker compose -f docker-compose.yml -f docker-compose.pocket.yml up -d --build
```

The first start builds Pocket TTS and downloads its model. When it is ready,
refresh the app's voice picker and choose Pocket Alba, Anna, Marius, or Jean.
The Pocket container is private to the Compose network. The same Cedar address,
owner key, library, and saved reading positions continue to work.

Pocket's server returns audio without word timestamps. Cedar estimates each
word's timing from the finished audio, so highlighting is approximate. Cedar
encodes Pocket's WAV response to MP3 with `lame`; the standard Cedar image
already includes it. If Pocket is unavailable, existing Kokoro voices still
work. Switching voices generates separate cached audio.

On a four-core VM, start with `CEDAR_TTS_CONCURRENCY=1`,
`CEDAR_KOKORO_CPUS=3`, and the override's default
`CEDAR_POCKET_CPUS=2`. The Pocket setup prepares up to
six upcoming sentences in the cache (`CEDAR_TTS_LOOKAHEAD=6`). It can only
prepare audio as fast as the VM generates it, so some pauses may remain if
inference takes longer than playback. The CPU limits are ceilings, not reserved cores.
Pocket live reading also begins warming the first few lines as soon as Cedar receives
the captured page, before the app requests speech for each line.

#### Engine and model

Three `.env` values choose what works behind the voices — and each one changes
how Pocket sounds, so Cedar keys its audio cache on them and a switch
re-synthesizes the Pocket clips.

**The engine** (`CEDAR_POCKET_IMPL`, default `python`). The Python image is
the PyTorch engine upstream packages, and runs on any x86-64 or ARM64 host.
The `rust` image instead carries upstream's standalone binary — the same
`/tts` API in about 25 MB on plain glibc, instead of gigabytes of wheels, and
quicker to start. Its x86-64 build needs AVX2 (Intel Haswell, AMD Zen or newer)
and cannot run on a CPU without them: the container checks and refuses with a
clear message, so an N5105-side box stays on the Python engine. An aarch64
host needs nothing special, so the ARM64 profile runs the Rust engine unless
you set `CEDAR_POCKET_IMPL=python` yourself.

**The model** (`CEDAR_POCKET_MODEL`, default `english`). Pocket's server runs
one model for every voice, and upstream ships a family of small and faster
English ones alongside the default: `english_18m_2026-10`, `english_7m_2026-10`
and `english_2m_2026-10` (each also in a `_refl` variant). The small models
prepare audio clearly faster on a CPU, at the cost of faithfulness: they
sharpen sibilants noticeably, stop sentences a touch sooner, and carry more
variation between retakes — their threshold for ending a word is looser than
the default model's. On a slow box choose `english_7m_2026-10` and compare
against `english` before settling.

**Int8 inference** (`CEDAR_POCKET_QUANTIZE`, default off). Setting it to `1`
hands the engine quantized weights (upstream's `--quantize`): on x86-64,
upstream measures roughly 1.3x faster realtime with half the memory, which
is why an N5105-class VM wants it. Keep it off on ARM64 — the int8 backend
(`torchao`) ships no ARM64 wheels, and the engine's fallback there runs
slower than the float engine. Quantized weights draw different audio from
the same model, so Cedar keys its cache on this too and the switch
re-synthesizes the Pocket clips once.

The pinned release (`CEDAR_POCKET_VERSION`) is a fourth engine knob, kept in
step with `Dockerfile.pocket`'s build args by the compose override; leave it
alone unless you bump the pin yourself. After any change of these,
run the engine contract probe (`tools/pocket_contract_probe.py`) against the
live engine to confirm its transport and audio shape still match what Cedar
expects; the probe's header shows how to call it. It needs Python 3 and
nothing else.
On Snapdragon / Windows on Arm, the same override works next to the ARM64 profile; see
the [ARM64 guide](docs/windows-arm64.md#3-optional-pocket-tts-voices) for the command.
To return to the standard setup:

```bash
docker compose -f docker-compose.yml -f docker-compose.pocket.yml down
docker compose up -d
```

Do not add `-v` to `down`: the named volumes hold Cedar's library and key.

#### Cloned voices: your own recordings

Pocket can clone a voice from a short recording, so a voice can be someone the
built-in list does not have. Two things are needed.

**The model weights that can clone.** They are gated on Hugging Face: accept
the terms at [huggingface.co/kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts),
create a read token, and put it in `.env`:

```bash
HF_TOKEN=hf_...
```

Without a token Pocket runs the model that cannot clone, and every attempt to
speak with a cloned voice fails. Its built-in voices keep working.

**The recordings.** Put them in `voices/` next to the compose files, and name
them in `voices/manifest.json` (copy `voices/manifest.example.json` to start):

```json
{
  "narrator": { "id": "af_pocket_narrator", "file": "narrator.wav" }
}
```

The id decides how the voice is grouped and named: `af_`/`am_`/`bf_`/`bm_` is
the language and gender, and the picker calls it "Pocket Narrator". The file
is a 16-bit PCM WAV of one speaker — about ten to twenty seconds of clean
speech. 24-bit and float WAVs are not read by Pocket's image, and a recording
longer than the speech it needs is encoded in full, so keep it short. The
sample's quality is what you hear, so a noisy recording gives a noisy voice.
Both the recordings and the manifest stay on this machine (`voices/.gitignore`);
only the container that speaks them sees them.

Then start the stack as above. The Pocket container fetches each sample over
the Compose network, so nothing is published to your LAN, and the voice shows
up in the app's picker next to the built-in Pocket voices. Cedar reads the
manifest when it starts, so restart it after adding or renaming a voice.

Pocket keeps only two voices in memory at a time and re-encodes a recording
whenever it switches away from it, which is a pause you can hear. Converting
the recordings once — the model is loaded once per file, so this is slow the
first time and never again — turns a switch into a file read:

```bash
mkdir -p voices/exported
for f in voices/*.wav; do
  n=$(basename "$f" .wav)
  docker compose -f docker-compose.pocket.yml run --rm --no-deps \
    -v ./voices:/voices pocket \
    pocket-tts export-voice "/voices/$n.wav" "/voices/exported/$n.safetensors"
done
```

Point the manifest at `exported/narrator.safetensors` afterwards and restart
Cedar. The exported files are written by the container's own user, so on
Linux they belong to uid 1000 rather than to you. A cloned voice is a Pocket
voice in every other respect: it has no word timestamps, so its highlight is
estimated the same way.

### Optional: OmniVoice voices (English and Tagalog)

With an NVIDIA GPU, [OmniVoice](https://github.com/k2-fsa/OmniVoice) adds four
voices: Ava and Noah in English, Maya and Andres in Tagalog, which Kokoro does not
speak. Kokoro keeps every language it has. You need the NVIDIA driver, the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html),
about 4.5 GB of free video memory and 12 GB of disk:

```bash
docker compose -f docker-compose.yml -f docker-compose.omnivoice.yml up -d --build
```

If you also use Pocket, add `-f docker-compose.pocket.yml` before `up`. The first start
downloads the model (about 3 GB); the voices appear in the app's picker once it is loaded.

**The model weights are licensed CC-BY-NC: non-commercial use only.** Cedar's own
license does not change that.

- **Tagalog documents** are recognized when they are imported and read by Maya
  unless you pick another voice. Documents imported before you added OmniVoice were
  not recognized: import them again, or choose the voice for them yourself.
- **Highlighting is estimated**, as it is for Pocket: OmniVoice reports no word times.
- **Numbers** are read from the digits. Years, prices and "12,500" usually come out
  right; a long bare number such as "2345" may not. A
  [word substitution](#word-substitutions) scoped to `omnivoice` fixes one that matters.
- **Speed:** an RTX 4080 SUPER needs about 0.15 to 0.3 seconds per second of speech.
  `CEDAR_OMNIVOICE_STEPS=16` in `.env` halves that at some cost in quality; changing it
  makes the voices and their cached audio again.

How good is the Tagalog? OmniVoice was trained on very little of it, so it was checked:
a speech recognizer misheard 2 to 6% of the words of the two voices over twelve
sentences, against 11% for recordings of real speakers reading the same ones. That
says the words are clear, not that the accent is native; listen before you settle on it.

**Your own recordings.** Put a WAV of one speaker, 3 to 10 seconds of clean speech, in
`voices/` and name it in `voices/omnivoice.json` (copy `voices/omnivoice.example.json`):

```json
{
  "lola": { "id": "tf_omni_lola", "file": "lola.wav", "text": "The exact words the recording says." }
}
```

The id starts with the language and gender: `tf_`/`tm_` for Tagalog, `af_`/`am_` for
English. Record in the language the voice will read, or its accent carries over. Then
run `docker compose -f docker-compose.yml -f docker-compose.omnivoice.yml restart omnivoice`.
If you replace a recording later, give it a new id, because audio already cached under the old one is
kept. Use only voices you have permission to copy.

### Voice blends

Kokoro can average two voices into one, so Cedar offers a few blends in the voice
picker: "Addie & Lily" (Addie and Lily, half each) and "Addie & Lily (2:1)" (two
thirds Addie), "Heart & Bella", "Nicole & Emma", "Echo & Daniel" and "Michael &
George". A blend is one voice with traits of both, not two voices taking turns —
pick one and every sentence is read in it.

You can also ask for a blend of your own, in any proportion, through the API:

```bash
curl -X PUT http://<this-machine>:8000/api/settings \
  -H "Authorization: Bearer <owner-key>" -H "Content-Type: application/json" \
  -d '{"voice":"af_aoede(2)+bf_lily(1)"}'
```

The engine understands `+` to add a voice and `-` to take one away, with optional
weights in parentheses; without weights the voices are mixed evenly. Cedar passes the
mix straight to Kokoro, and the language follows the first voice in it. Blends are
cached like any other voice, so switching back and forth does not re-synthesize
what you have already heard.

<details>
<summary><b>Choose the key or the port yourself</b></summary>

<br>

```bash
cp .env.example .env      # set CEDAR_KEY (16+ characters), CEDAR_PORT, CEDAR_SERVER_NAME …
docker compose up -d
```

Everything you can set is under [Configuration](#configuration).

</details>

<details>
<summary><b>NVIDIA GPU</b></summary>

<br>

CPU Kokoro is about 3–4× realtime on an Apple Silicon Mac — comfortable for
listening, with a short wait before the first sentence of a fresh document.
On an NVIDIA GPU it is effectively instant (~40× realtime). With the
[NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html) installed:

```bash
docker compose -f docker-compose.yml -f docker-compose.gpu.yml up -d
```

</details>

<details>
<summary><b>Reaching it from outside your home</b></summary>

<br>

The app needs to reach the server wherever you are. Two good options:

- **A VPN / mesh** (Tailscale, WireGuard): keep the server on your LAN and use
  its VPN address in the app. Nothing is exposed — this is the recommended way.
- **A reverse proxy or tunnel** (Caddy, nginx, a Cloudflare Tunnel) in front
  of port 8000, with HTTPS. Read [Security](#security) first.

</details>

<details>
<summary><b>Updating</b></summary>

<br>

```bash
git pull
docker compose up -d --build
```

Your library, key and audio cache live in the `cedar-data` volume and carry
over.

</details>

## How it works

```
 Cedar app (iPhone · iPad · Android)         Authorization: Bearer <owner key>
            │
            ▼
   ┌──────────────── your machine (docker compose) ─────────────────┐
   │  cedar-server (:8000)  ──►  Kokoro-FastAPI (:8880, internal)   │
   │   library · sentences · settings                                │
   │   per-sentence TTS + disk cache                                 │
   └─────────────────────────────────────────────────────────────────┘
```

## Security

PDF imports, cover rendering and highlighting run in disposable worker processes.
At most two workers run together, each with a 30-second deadline and a 32 MiB
result limit. Linux workers also have a 768 MiB address-space limit and a CPU
time limit, and run with a single malloc arena so the parser's own threads
cannot reserve their way past that limit before it reads a page. PDF imports
accept at most 2,000 pages and 16 MiB of extracted text; documents above these
limits are rejected. Other operating systems retain the process, deadline,
concurrency and output limits, but lack the Linux memory cap. Pocket drops to an
unprivileged user before serving; existing model-cache volumes are reused and
their ownership are adjusted on first start after this update.
Authenticated thumbnail responses allow only private client caching. If a proxy
cached thumbnails before this update, purge those existing cached responses.

HTTP sends the owner key and document contents unencrypted, including on Wi-Fi.
For encrypted access, use a trusted VPN or HTTPS. An optional direct HTTPS
override is available if you already have a certificate trusted by your devices:

1. Set `CEDAR_TLS_CERT_DIR` in `.env` to a directory containing `fullchain.pem`
   and `privkey.pem`. The certificate must match the hostname used in the app.
2. Give the Cedar process (UID/GID 1000) read access to that directory and key.
   Keep the private key restricted, for example to its owner and group with mode 0640.
3. Run `docker compose -f docker-compose.yml -f docker-compose.https.yml up -d --build`.
   For Pocket or OmniVoice, add its `-f docker-compose.….yml` before `up`.
4. Update the app's server address to `https://your-hostname:8000` (or your configured port).

This override serves HTTPS on the existing port; it does not issue or renew
certificates. Renew them through your certificate provider and restart Cedar
to load the replacement. Do not disable certificate verification in the app.

The server is written expecting its port to end up on the internet, but the
safe default is still: don't. On your LAN or a VPN it cannot be reached from
outside at all. If you do publish it:

- **Only behind HTTPS.** The key travels in a header on every request; on
  plain HTTP anyone on the path can read it. Put Caddy, nginx or a Cloudflare
  Tunnel in front, and set `CEDAR_BIND=127.0.0.1` so the plain port is not
  reachable from the network as well. Docker publishes ports *around*
  ufw/firewalld: a `ports:` line is open even when the host firewall says
  otherwise, and `CEDAR_BIND` is the switch that actually closes it.
- **Tell it about the proxy.** Set `CEDAR_TRUSTED_PROXIES` to the proxy's
  address so the wrong-key throttle sees real client addresses; otherwise every
  visitor shares the proxy's.
- **The key is the only lock.** 16+ characters of plain ASCII (the server
  refuses to start with less); the generated one is 32. To rotate it, set a new
  `CEDAR_KEY` (or delete `cedar.key` from the data volume), restart, and pair
  your devices again. A generated key is printed once, on the first start, so
  `docker compose logs` shows it until the container is recreated; after that,
  `docker compose exec -u cedar cedar cat /data/cedar.key`.

What the server does on its own:

- Every path except `/` and `/api/health` needs the key — the API schema is
  not published, and an unknown path is a 401, not a 404. The comparison is
  constant-time. 30 wrong keys from one address in 10 minutes means 429 for
  the rest of the window; a correct key is never throttled, so an attacker
  who shares your address (a NAT, a proxy) cannot lock you out.
- Request bodies are capped before they are parsed (`CEDAR_MAX_BODY_MB`,
  `CEDAR_MAX_UPLOAD_MB`).
- "Import from link" refuses private, loopback, link-local, CGNAT and
  cloud-metadata addresses at every redirect hop, and pins the connection to
  the address it validated so a DNS answer can't be swapped underneath it.
  Downloads are capped (`CEDAR_MAX_FETCH_MB`).
- EPUBs are decompressed under a budget with XML entities, DTDs and network
  access disabled.
- The container runs as an unprivileged user with every capability dropped
  and no route back to root; only Kokoro's port is reachable from the API
  container, and Kokoro's port is not published at all.
- Responses carry `nosniff` / `no-store` headers; the server does not name
  its software.

## Configuration

All optional; set them in `.env` (compose reads it) or the environment.

| Variable | Default | What it does |
|---|---|---|
| `CEDAR_KEY` | generated | The owner key. Generated on first start and kept in the data volume as `cedar.key` when unset. |
| `CEDAR_TTS_KEY` | unset | Enables the OpenAI-compatible speech API at `/v1` (`POST /v1/audio/speech`, `GET /v1/models`, `GET /v1/audio/voices`). This key opens `/v1` only and the owner key does not; 16+ characters, different from `CEDAR_KEY`. Point an OpenAI client at `http://<server>:8000/v1` with this as its API key. `response_format` may be `mp3`, `wav` or `pcm`; OpenAI voice names map to Kokoro voices, and Kokoro ids, blends and Pocket voices pass through. `speed` is ignored. |
| `CEDAR_SERVER_NAME` | `My Cedar server` | Shown in the app's Profile tab. |
| `CEDAR_PORT` | `8000` | Host port (compose only). |
| `CEDAR_DATA` | `/data` in the container | Where the database, uploads and audio cache live. |
| `CEDAR_KOKORO_URL` | `http://kokoro:8880` | The voice engine. |
| `CEDAR_TTS_CONCURRENCY` | `1` | Maximum simultaneous uncached speech jobs per server process. Increase for GPU hosts if useful. |
| `CEDAR_TTS_LOOKAHEAD` | `3` | Upcoming sentences to warm into the audio cache after a document speech request (0–10); `0` disables look-ahead. |
| `CEDAR_KOKORO_CPUS` | `0` | Kokoro CPU-time budget (compose only); `0` is unlimited. Try `3` on a four-core server. The ARM64 profile defaults to `3` for the 6-core Snapdragon X2 Plus. |
| `CEDAR_DEFAULT_VOICE` | `af_heart` | Voice for English until you pick one. |
| `CEDAR_AUDIO_BITRATE_KBPS` | `64` | Bitrate of the mp3 sent to the app. Keep ≥ 64 (see `cedar/config.py` for why). |
| `CEDAR_AUDIO_CACHE_GB` | `0` | Shed least-recently-played sentence clips once the audio cache grows past this many GiB; `0` keeps it unbounded. The cache shares no clips between sentences, so this is safe to set by listening habits (see `cedar/config.py`). |
| `CEDAR_MAX_UPLOAD_MB` | `100` | Largest PDF/EPUB upload. |
| `CEDAR_MAX_FETCH_MB` | `60` | Largest page/PDF "import from link" will download. |
| `CEDAR_MAX_BODY_MB` | `8` | Largest body of any other request (pasted text, live pages). |
| `CEDAR_BIND` | `0.0.0.0` | Interface the port is published on (compose only). `127.0.0.1` when a reverse proxy on this machine fronts it. |
| `CEDAR_TRUSTED_PROXIES` | `127.0.0.1` | Reverse proxies whose `X-Forwarded-For` is believed, as IPs or CIDRs (compose only). |

On small CPU servers, synthesis runs one uncached
sentence at a time so prefetch requests do not compete for CPU. Cached audio
still returns immediately. In `.env`, set `CEDAR_KOKORO_CPUS=3` to leave some
CPU capacity for the host operating system and other services, then apply with
`docker compose up -d --build`. This budget can slow generation; check that
fresh audio stays ahead of playback before reducing it further. The speech
model still needs substantial CPU for new audio; existing cached sentences
need no inference. Keep the audio cache volume when recreating containers.

Document narration also warms the next three sentences into the disk cache.
This bounded look-ahead requires no app update and gives synthesis a head start
while a returned clip plays. Requested audio takes priority over queued
background work; already-running synthesis finishes so its result can be reused.
Set `CEDAR_TTS_LOOKAHEAD=0` to disable it. The cache is on the server, so network
delivery and the app's own playback buffering still matter. Look-ahead cannot
prevent sustained pauses if generation is slower than your playback rate.

New synthesis jobs log timing under `cedar.tts` in `docker compose logs cedar`
and `/data/logs/cedar.log`. `queue_s` is the wait for a synthesis slot;
`synth_s` includes Kokoro requests, and `processing_s` covers encoding and other
processing. `audio_s` is the clip duration. `rtf` is generation/processing time
divided by audio duration, excluding queue time: below `1` is faster than normal
playback; at 2× playback it must stay below `0.5` to keep up. `source=lookahead`
identifies background generation. Timing lines identify clips by a hash rather
than logging their text.

Each upstream speech call owns a private HTTP connection pool, closed after
success, failure, or cancellation; later jobs do not wait on a pool shared with
earlier calls. Complete speech jobs have an absolute `CEDAR_TTS_TIMEOUT` limit
(default 120 seconds) once their synthesis slot starts, covering upstream reads,
format fallback, and processing. Queue wait is logged separately. Pocket streams
retain their deadline including queue wait. Connection cleanup is independently
bounded to five seconds and joined during shutdown. Transport failures are not
automatically retried, so recovery does not replay partially generated audio.

A few server-side knobs can also be changed at runtime with the key:

```bash
curl -H "Authorization: Bearer $KEY" http://localhost:8000/api/settings/server
curl -X PUT -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
     -d '{"catalog_full": true}' http://localhost:8000/api/settings/server
```

### Word substitutions

The voice can be told to say something other than what the text says — for a
name the G2P mangles, an abbreviation that wants spelling out, or a word the
owner would rather not hear. The rules are a server knob:

```bash
curl -X PUT -H "Authorization: Bearer $KEY" -H 'Content-Type: application/json' \
     -d '{"substitutions": {"en": {"Kokoro": "Koh-KOH-roh"}, "*": {"Mr.": "Mister"}}}' \
     http://localhost:8000/api/settings/server
```

The map is `{language: {word: replacement}}`, with `"*"` for the rules that
hold in every language. A respelling that suits one engine can sound wrong on
another, so a language's rules can also be scoped to an engine, `kokoro`,
`pocket` or `omnivoice` (the voice decides which), with `"*"` meaning all of them:

```json
{"en": {"Mr.": "Mister", "pocket": {"Kokoro": "Ko-ko-ro"}, "kokoro": {"Kokoro": "Koh-KOH-roh"}}}
```

Plain `word: replacement` entries apply to every engine, so existing rules keep
working; the server stores and returns the nested
`{language: {engine: {word: replacement}}}` form. When rules name the same word
the most specific wins: language + engine, then the language's own, then `"*"`
+ engine, then `"*"`. Replacements are respelled text, not phoneme markup.

There is also a small editor at `http://<server>:8000/substitutions`. The page
itself loads without the key (a browser cannot send one while navigating) but
holds no data: paste the owner key into it and it reads and saves the rules
through the same gated `/api/settings/server`. The key stays in that tab's
`sessionStorage` only, and the page's Content-Security-Policy allows nothing
external. Saving replaces the whole rule set; if the server's copy changed
since the page loaded, it asks before overwriting.

Matching is literal and whole-word — `cat` replaces
`cat` and `Cat`, but not `cats` — and the replacement is spoken verbatim.
The text on the screen is left alone: only the voice changes, and the word
highlight still lights the words the reader is looking at.

To match case, give the rule as `{"to": replacement, "case": true}` instead of
a plain string (the editor has a Match case checkbox). `"US"` then replaces
`US` but not `us`, compared character for character:

```json
{"en": {"US": {"to": "United States", "case": true}, "Ave.": "Avenue"}}
```

A longer rule is tried before a shorter one whether or not either matches
case. When two rules of the same length fit the same word, the more specific
layer wins, then the one that matches case. A tool that rewrites the rules as
plain strings drops the flags.

The rules also apply to the [OpenAI-compatible speech API](#optional-openai-compatible-speech-api),
which speaks the same substituted text as the reader.

## Optional: the book store (public-domain classics)

<img src="docs/img/store.webp" width="230" align="right" alt="The Classics tab: a featured book, Top Books and Fiction shelves">

Cedar can serve a built-in store of Project Gutenberg books — browse, search,
covers, one-tap add to library. It is off until the books are there; without
them the app simply hides the **Classics** tab.

One command, with the server already running:

```bash
docker compose run --rm classics
```

It downloads the 1,000 most-read books straight from Project Gutenberg into
the server's data volume, then exits. Nothing is installed on the host and the
server needs no restart: the Classics tab is there the next time the app opens.

Options go after it (`…` is `docker compose run --rm`):

| Run | You get | Disk | Takes |
|---|---|---|---|
| `… classics` | the 1,000 most-read | ~1 GB | tens of minutes |
| `… classics --top 5000` | a bigger shelf, any number | ~0.7 MB a book | grows with the number |
| `… classics --all` | the whole corpus, ~47,000 books | ~27 GB | hours |

<br clear="right">

**Run it again any time.** It fetches only what is missing, so an interrupted
download, or a bigger `--top` later, picks up where the last run stopped.

| Option | |
|---|---|
| `--top N` | The N most-read books. Default `1000`. |
| `--all` | Everything. Wants about 40 GB free while it unpacks, and says so before it starts. |
| `--cutoff YEAR` | The copyright line: authors who died in or before this year. Default `1971`; see the note below. Remembered for later runs. |
| `--refresh` | Rebuild the catalog from a fresh Project Gutenberg dump. |

<details>
<summary><b>Without Docker</b></summary>

<br>

```bash
tools/gutenberg/get-classics.sh --out <data>/gutenberg    # same options
```

Needs `python3`, `curl` and `rsync`. With Pillow installed
(`pip install pillow`) it also retires the watermarked auto-generated covers;
without it they are kept, and the script says so.

</details>

<details>
<summary><b>The same thing by hand</b></summary>

<br>

Into the server's data directory (`docker volume inspect cedar-server_cedar-data`
shows where that is, or bind-mount your own path in `docker-compose.yml`):

```bash
cd <data>/gutenberg
curl -LO https://www.gutenberg.org/cache/epub/feeds/rdf-files.tar.bz2
python3 <repo>/tools/gutenberg/gutenberg_ingest.py --rdf rdf-files.tar.bz2 --out .

# texts, in one bundle (fast):
curl -LO https://www.gutenberg.org/cache/epub/feeds/txt-files.tar.zip
python3 <repo>/tools/gutenberg/gutenberg_extract_txt.py --bundle txt-files.tar.zip --out .

# covers, from the master mirror:
rsync -a --files-from=covers.list aleph.gutenberg.org::gutenberg-epub raw/

python3 <repo>/tools/gutenberg/gutenberg_ingest.py --mark-files --out .        # record what's on disk
python3 <repo>/tools/gutenberg/gutenberg_debrand_covers.py --out . --apply     # drop watermarked auto-covers (needs Pillow)
```

</details>

What ends up on the shelf:

- The filter keeps works whose every author/translator died in or before
  **1971** (public domain in Canada; also US-cleared since the source is
  Project Gutenberg). Pass `--cutoff` for your jurisdiction — e.g. life+70
  countries want `--cutoff 1955`. The choice is remembered for later runs.
- Books outside that filter, and titles on the explicit / racist-ideology
  lists, are kept in the index with `curated=0` and hidden until you set the
  `catalog_full` knob.
- Texts are served with the Gutenberg header/footer/license stripped (the
  texts are public domain; the trademark is not).
- The full corpus is ~27 GB on disk.

## Running without Docker

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt
# Kokoro must be reachable; the simplest is its own container:
docker run -d -p 8880:8880 ghcr.io/remsky/kokoro-fastapi-cpu:v0.9.0
CEDAR_DATA=./data .venv/bin/uvicorn cedar.main:app --host 0.0.0.0 --port 8000
```

`lame` on the PATH is optional but recommended (`brew install lame`,
`apt install lame`): it halves the audio payload.

## API

Everything is under `/api`, JSON, and needs the key; only `/api/health` (and
the status page at `/`) is open.

| | |
|---|---|
| `GET /health` | open — `{ok, server, version, mode, name, kokoro_ok}` |
| `GET /me` | the owner, shaped like an account the app can show |
| `GET /voices` · `GET /voices/{id}/preview` | voice list with per-language defaults; a spoken intro. `names` names the voice blends |
| `GET/PUT /settings` | synced preferences: `voices` (per language), `speed`, `theme` |
| `GET/PUT /settings/server` | server knobs (book store switch, dictionary/translation tuning) |
| `GET /documents` · `POST /documents` (multipart PDF/EPUB/TXT/MD) · `POST /documents/from_url` · `POST /documents/from_text` | the library |
| `GET /documents/{id}` · `/sentences` · `/tts/{idx}` · `/pdf` · `/thumb` · `/media/{ord}` · `/rects/{idx}` · `/at` | reading |
| `POST /documents/{id}/progress` · `/voice` · `/generated` · `PATCH` · `DELETE` | position, voice, offline mark, rename/move, delete |
| `GET/POST/DELETE /documents/{id}/bookmarks[/{idx}]` · `/highlights[/{hid}]` | marks |
| `GET/POST/PATCH/DELETE /folders` | library folders |
| `GET /catalog` · `/catalog/search` · `/catalog/books/{gid}` · `/cover` · `POST …/add` | the book store |
| `GET /define?word=&lang=&to=` | dictionary look-up (+ translations) |
| `POST /live/sentences` · `POST /live/tts` | read text the app already has on screen |

`/tts` returns `{format, audio_b64, words:[{start,end,cs,ce}], duration}`.

### Optional OpenAI-compatible speech API

Cedar can also answer the OpenAI text-to-speech API, so tools that already speak
it (an OpenAI SDK, Open WebUI, and the like) can use your Cedar voices. It is off
until you set `CEDAR_TTS_KEY` (16+ characters, different from `CEDAR_KEY`). That
key opens `/v1` and nothing else, and the owner key does not open `/v1`, so such
a client can never reach your library.

Point the client's base URL at `http://<server>:8000/v1` and use the TTS key as
its API key:

```bash
curl http://localhost:8000/v1/audio/speech \
     -H "Authorization: Bearer $CEDAR_TTS_KEY" -H 'Content-Type: application/json' \
     -d '{"model": "tts-1", "voice": "alloy", "input": "Hello from Cedar."}' \
     --output hello.mp3
```

| | |
|---|---|
| `POST /v1/audio/speech` | the same body as OpenAI's (`input`, `voice`, `response_format`); answers with raw audio |
| `GET /v1/models` | `tts-1`, `tts-1-hd`, `gpt-4o-mini-tts`, `kokoro` |
| `GET /v1/audio/voices` | the OpenAI voice names, then the engine's own voice ids |

- `response_format` is `mp3` (the default), `wav` or `pcm`. Anything else is a 400.
- `input` is limited to 4096 characters, as in OpenAI's API.
- OpenAI voice names (`alloy`, `ash`, `ballad`, `coral`, `echo`, `fable`, `nova`,
  `onyx`, `sage`, `shimmer`, `verse`) speak the nearest Kokoro voice. A Kokoro id,
  a blend or a Pocket voice is passed through unchanged, and leaving `voice` out
  uses your main reading voice.
- `model`, `speed` and `instructions` are accepted and ignored.
- Your [word substitutions](#word-substitutions) apply here too.
- Errors come back in OpenAI's `{"error": {...}}` shape.
- Audio made for this API is not added to the disk cache, so this key cannot fill
  the disk. A sentence the reader has already cached is still served from there.
- There is no word timing in this API; use `/api/live/tts` for that.

### Optional Pocket stream for Android clients

`POST /api/live/tts/stream` lets an updated client start playing Pocket audio
before inference finishes. This is Cedar's own protocol, not an OpenAI-compatible
endpoint (see [the OpenAI-compatible speech API](#optional-openai-compatible-speech-api) for that). `/api/live/tts` keeps its existing complete MP3 response and word map.
Use the usual `Authorization: Bearer <owner-key>` (or `X-Cedar-Key`) and JSON:

```json
{"text":"Hello there.","voice":"af_pocket_alba"}
```

`text` is trimmed, must be nonempty, and may contain at most 2,000 characters.
The voice must be explicit: `af_pocket_alba`, `af_pocket_anna`,
`am_pocket_marius`, or `am_pocket_jean`. There is no default-voice selection or
automatic engine fallback. Invalid text/voice returns 400, oversized text 413,
and a server without `CEDAR_POCKET_URL` returns 503, before streaming begins.

A valid request returns HTTP 200 with `Content-Type: application/x-ndjson`,
`Cache-Control: no-store`, and `X-Accel-Buffering: no`. Read UTF-8 JSON one line
at a time; HTTP/network chunks are not message boundaries. Each line ends in
`\n`, and every line is smaller than 12 KiB. A successful response follows:

```json
{"type":"metadata","version":1,"format":"pcm_s16le","sample_rate":24000,"channels":1,"voice":"af_pocket_alba"}
{"type":"audio","seq":0,"sample_offset":0,"audio_b64":"AQABAA=="}
{"type":"end","audio_frames":1,"pcm_bytes":4,"samples":2,"duration":0.00008333333333333333}
```

The audio is raw signed 16-bit little-endian PCM, 24,000 samples/second, mono;
there is no WAV/MP3 header in the decoded bytes. Each `audio_b64` decodes to a
nonempty, even number of bytes, at most 8,192. `seq` starts at zero and increases
by one; `sample_offset` is the number of preceding decoded bytes divided by two.
The end frame reports the total audio-frame count, decoded PCM bytes, sample
count, and duration in seconds (`pcm_bytes / 48000`). Pocket's streaming WAV
headers use placeholder lengths; Cedar validates the audio format and strips
the header while forwarding bounded PCM pieces. It validates finite declared
lengths and sample alignment, but clean upstream completion of a placeholder
WAV cannot prove that the engine spoke every word of the supplied text.

After HTTP 200, upstream errors, malformed/truncated WAV, output-limit failures,
or deadline expiry terminate with this frame instead of `end`:

```json
{"type":"error","code":"voice_service_failed"}
```

An error may arrive before metadata or after some audio. The Android client must
require metadata version 1 before audio, validate sequence/offsets, and count
decoded frames/bytes/samples. Only one `end` with matching totals means transfer
success. EOF without `end`, partial/invalid JSON, an `error`, inconsistent totals,
or anything following a terminal frame means failure. Stop the player and
discard buffered audio on failure; do not automatically replay a sentence via
the MP3 endpoint after partial playback. Closing the HTTP call cancels queued
or active streaming inference. An Android `TextToSpeechService` should call
`SynthesisCallback.start(24000, AudioFormat.ENCODING_PCM_16BIT, 1)` after validated
metadata, then pass decoded PCM to `audioAvailable()` in pieces no larger than
`getMaxBufferSize()`, respecting sample boundaries and callback return codes.
Call `done()` only after a verified `end`; call `error()` on failure. Decode and
deliver frames on the synthesis worker with bounded buffering; cancel the
network call on stop, seek, or voice change. A standalone player may instead use
24 kHz mono PCM16 `AudioTrack` in `MODE_STREAM`. Apply playback speed locally.

Streaming supplies no word timestamps, estimated highlighting, or disk-cache
entry. It uses the same `CEDAR_TTS_CONCURRENCY` slots and foreground FIFO queue
as complete speech requests, ahead of pending lookahead work. The absolute
`CEDAR_TTS_TIMEOUT` deadline includes queue wait, upstream reads, and delivery to
the client (default 120 seconds). Cedar buffers what the client has not read yet,
so a slow client does not hold the slot: it is released when the engine finishes,
or on error, timeout, or disconnect. A stream accepts at most 64 KiB of WAV headers
and 14,400,000 PCM bytes (five minutes), and unread audio is dropped at the deadline.
First-audio timing is logged as `tts stream first_audio` with `queue_s` and
`first_pcm_s`; metadata receipt alone does not measure first playable audio.
PCM plus base64 uses more bandwidth than the existing MP3 response. Reverse
proxies must pass through streaming bodies without buffering to retain the
latency benefit. Pocket model quantization and the Compose settings are unchanged.
For the complete MP3 endpoints, audio is synthesized at 1.0× and cached on disk
by (text, voice); the app changes tempo with its player's playback rate so word
timestamps stay valid.

## Development

```bash
.venv/bin/ruff check cedar tools tests
.venv/bin/pytest -q                      # runs the real app with a stubbed voice engine
.venv/bin/python tools/lang_selftest.py  # language detection fixtures
.venv/bin/python tools/align_selftest.py # word-timestamp alignment fixtures
```

Layout:

```
cedar/
  main.py        app assembly: logging, startup migrations, the key gate, routers, status page
  auth.py        the owner key (env → file → generated), constant-time compare, guess throttling
  bodylimit.py   request-body ceilings, enforced before parsing
  textsafe.py    network strings made safe for a log line
  config.py      every CEDAR_* variable
  db.py          SQLite schema (numbered migrations) + all queries
  settings.py    synced preferences + server knobs
  chunker.py     PDF/EPUB/article/plain-text → sentences, headings, chapters
  lang.py        language detection + the one-voice-per-language rules
  tts.py         Kokoro client, word alignment, mp3 re-encode, disk cache
  pdflayout.py   word boxes for the original-PDF view
  safefetch.py   SSRF-safe fetching for "import from link"
  dictionary.py  word look-up (Wiktionary / Datamuse / dictionaryapi race + cache)
  translate.py   translations for the definition card
  catalog.py     the Gutenberg book store
  routes/        one router per area
tools/           self-tests and the Gutenberg corpus builders
tests/           pytest suite
```

## About

cedar-server is a self-hosted backend for the Cedar app, built for one
person's library: one owner, one key, any number of devices. MIT licensed.

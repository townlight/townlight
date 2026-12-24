# Townlight third-party notices

Product: Townlight 1.11.0-1, Windows local desktop, product profile `inspections-preview`.
Source commit: `fc56a7b6`. Generated 2026-12-02 from the extracted MSI payload
and the lock files that built it. Do not edit the manifest block by hand; the test
`tests/test_third_party_notices.py` compares it with the payload.

This file is staged into the installed product at `runtime/payload/THIRD-PARTY-NOTICES.md`
by `desktop/scripts/stage-third-party-notices.py`.

## How this file is checked

The blocks marked `BEGIN TOWNLIGHT ... MANIFEST` are machine-readable. Each line is
`- <id> | <license>`. The test derives the payload set from `*.dist-info` metadata, the
bundled program markers, the shipped fonts and the model manifests. It derives the npm
and Rust sets from `desktop/package-lock.json` and `desktop/src-tauri/Cargo.lock`.
When `TOWNLIGHT_PAYLOAD` is not set the test skips, so CI without a built payload stays green.

## Payload packages

<!-- BEGIN TOWNLIGHT PAYLOAD MANIFEST -->
- python:aiofiles==25.1.0 | Apache-2.0
- python:alembic==1.18.5 | MIT
- python:alembic==1.20.1 | MIT
- python:amqp==5.4.2 | BSD
- python:annotated-doc==0.0.4 | MIT
- python:annotated-doc==0.0.7 | MIT
- python:annotated-types==0.8.0 | MIT
- python:anyio==4.14.2 | MIT
- python:anyio==4.16.0 | MIT
- python:argon2-cffi==25.1.0 | MIT
- python:argon2-cffi-bindings==26.2.0 | MIT
- python:asyncpg==0.32.0 | Apache-2.0
- python:bcrypt==5.1.0 | Apache-2.0
- python:beautifulsoup4==4.15.0 | MIT License
- python:billiard==4.3.2 | BSD
- python:celery==5.7.0 | BSD-3-Clause
- python:certifi==2026.11.20 | MPL-2.0
- python:cffi==2.1.1 | MIT-0
- python:charset-normalizer==3.5.3 | MIT
- python:click==8.5.1 | BSD-3-Clause
- python:click-didyoumean==0.3.1 | MIT
- python:click-plugins==1.1.1.2 | BSD-3-Clause
- python:click-repl==0.4.1 | MIT
- python:croniter==7.0.0 | MIT
- python:cryptography==51.0.0 | Apache-2.0 OR BSD-3-Clause
- python:dnspython==2.9.2 | ISC
- python:ecdsa==0.19.2 | MIT
- python:email-validator==2.3.0 | Unlicense
- python:et_xmlfile==2.0.0 | MIT
- python:fastapi==0.136.3 | MIT
- python:fastapi==0.165.0 | MIT
- python:fastapi-users==15.0.5 | MIT
- python:fastapi-users-db-sqlalchemy==7.0.0 | MIT
- python:greenlet==3.5.4 | MIT AND PSF-2.0
- python:greenlet==3.5.6 | MIT AND PSF-2.0
- python:h11==0.16.0 | MIT
- python:hatchling==1.33.0 | MIT
- python:httpcore==1.0.9 | BSD-3-Clause
- python:httptools==0.9.0 | MIT
- python:httpx==0.29.0 | BSD-3-Clause
- python:idna==3.20 | BSD-3-Clause
- python:keyring==25.7.0 | MIT
- python:kombu==5.7.0 | BSD-3-Clause
- python:lxml==6.2.1 | BSD-3-Clause
- python:makefun==1.16.0 | BSD 3-Clause
- python:mako==1.4.3 | MIT
- python:markupsafe==3.0.3 | BSD-3-Clause
- python:markupsafe==3.0.4 | BSD-3-Clause
- python:more-itertools==11.1.0 | MIT
- python:openpyxl==3.1.5 | MIT
- python:opentelemetry-api==1.45.3 | Apache-2.0
- python:packaging==26.2 | Apache-2.0 OR BSD-2-Clause
- python:packaging==26.4 | Apache-2.0 OR BSD-2-Clause
- python:passlib==1.9.5 | BSD-3-Clause
- python:pathspec==1.1.1 | MPL-2.0
- python:pdfminer.six==20260107 | MIT
- python:pdfplumber==0.11.11 | MIT
- python:pgvector==0.5.1 | MIT
- python:pillow==13.0.0 | MIT-CMU
- python:pip==26.3 | MIT
- python:pluggy==1.7.0 | MIT
- python:prompt_toolkit==3.0.53 | BSD-3-Clause
- python:psutil==7.2.2 | BSD-3-Clause
- python:psycopg2-binary==2.9.13 | LGPL-2.1-or-later (with exceptions)
- python:pwdlib==0.3.0 | MIT
- python:pyasn1==0.6.5 | BSD-2-Clause
- python:pycparser==3.12 | BSD-3-Clause
- python:pydantic==2.13.4 | MIT
- python:pydantic==2.14.4 | MIT
- python:pydantic-settings==2.16.3 | MIT
- python:pydantic_core==2.46.4 | MIT
- python:pydantic_core==2.50.5 | MIT
- python:pygments==2.20.0 | BSD-2-Clause
- python:pyjwt==2.15.1 | MIT
- python:pypdf==7.2.0 | BSD-3-Clause
- python:pypdfium2==5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses
- python:pytesseract==0.3.13 | Apache License 2.0
- python:python-dateutil==2.9.0.post0 | BSD-3-Clause OR Apache-2.0
- python:python-docx==1.2.0 | MIT
- python:python-dotenv==1.2.4 | BSD-3-Clause
- python:python-jose==3.5.0 | MIT
- python:python-multipart==0.0.32 | Apache-2.0
- python:python-multipart==0.0.34 | Apache-2.0
- python:pywin32==311 | PSF
- python:pyyaml==6.0.4 | MIT
- python:redis==7.4.1 | MIT
- python:regex==2026.11.30 | Apache-2.0 AND CNRI-Python
- python:reportlab==5.1.3 | BSD-3-Clause
- python:rsa==4.9.1 | Apache-2.0
- python:setuptools==84.2.1 | MIT
- python:six==1.17.0 | MIT
- python:soupsieve==4.1.4 | MIT
- python:sqlalchemy==2.0.51 | MIT
- python:sqlalchemy==2.0.58 | MIT
- python:starlette==1.10.0 | BSD-3-Clause
- python:starlette==1.3.1 | BSD-3-Clause
- python:tomlkit==0.15.3 | MIT
- python:trove-classifiers==2026.9.21.13 | Apache-2.0
- python:typing-inspection==0.4.2 | MIT
- python:typing-inspection==0.4.5 | MIT
- python:typing_extensions==4.16.0 | PSF-2.0
- python:tzdata==2026.6 | Apache-2.0
- python:tzlocal==5.4.5 | MIT
- python:uvicorn==0.55.0 | BSD-3-Clause
- python:vine==5.1.0 | BSD
- python:watchfiles==1.3.0 | MIT
- python:wcwidth==0.9.5 | MIT
- python:websockets==17.4 | BSD-3-Clause
- python:wheel==0.48.0 | MIT
- native:postgresql==17.10-2 | PostgreSQL
- native:pgvector==0.8.2 | PostgreSQL
- native:postgis==3.6.2 | GPL-2.0-or-later
- native:ollama==0.30.10 | MIT
- native:cpython==3.13.5 | PSF-2.0
- native:cpython-station==3.12.16 | PSF-2.0
- native:ffmpeg-station==N-128227-g4811625b5f | LGPL-3.0-or-later
- native:gstreamer==1.28.5 | LGPL-2.1-or-later
- native:gstreamer-dependencies | LGPL-2.1-or-later OR Apache-2.0 OR BSD-2-Clause OR BSD-3-Clause OR MPL-2.0 OR MIT
- native:tesseract==5.5.4 | Apache-2.0
- native:leptonica==1.87.0 | BSD-2-Clause
- native:tessdata-fast-eng==87416418657359cb625c412a48b6e1d6d41c29bd | Apache-2.0
- native:cactus-needle==3.1.0 | Apache-2.0
- native:cactus-whistle==3.1.0 | Apache-2.0
- native:ctranslate2==4.8.1 | MIT
- native:tokenizers==0.23.1 | Apache-2.0
- native:flatbuffers==25.12.19 | Apache-2.0
- native:openssl==3.5.9 | Apache-2.0
- native:microsoft-vc-runtime==14.50.35719.0 | LicenseRef-Microsoft-VCRedist
- native:zlib==1.3.2.1 | Zlib
- native:libffi | MIT
- native:sqlite==3.54.1 | Public domain
- native:bzip2==1.0.6 | bzip2-1.0.6
- native:xz | 0BSD
- native:expat==2.10.0 | MIT
- native:mpdecimal | BSD-2-Clause
- font:NotoSans-Regular.ttf | OFL-1.1
- font:NotoSansCJKsc-Regular.ttf | OFL-1.1
- font:Vera.ttf | Bitstream Vera
- font:VeraBd.ttf | Bitstream Vera
- font:VeraBI.ttf | Bitstream Vera
- font:VeraIt.ttf | Bitstream Vera
- model:faster-whisper-large-v3 | MIT
- model:cactus-whistle | Apache-2.0
<!-- END TOWNLIGHT PAYLOAD MANIFEST -->

Payload package count: 143
(109 Python distributions, 26 bundled programs and runtimes, 6 fonts, 2 model components.)

### Python distributions

| Distribution | Version | License |
| --- | --- | --- |
| aiofiles | 25.1.0 | Apache-2.0 |
| alembic | 1.18.5 | MIT |
| alembic | 1.20.1 | MIT |
| amqp | 5.4.2 | BSD |
| annotated-doc | 0.0.4 | MIT |
| annotated-doc | 0.0.7 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.14.2 | MIT |
| anyio | 4.16.0 | MIT |
| argon2-cffi | 25.1.0 | MIT |
| argon2-cffi-bindings | 26.2.0 | MIT |
| asyncpg | 0.32.0 | Apache-2.0 |
| bcrypt | 5.1.0 | Apache-2.0 |
| beautifulsoup4 | 4.15.0 | MIT License |
| billiard | 4.3.2 | BSD |
| celery | 5.7.0 | BSD-3-Clause |
| certifi | 2026.11.20 | MPL-2.0 |
| cffi | 2.1.1 | MIT-0 |
| charset-normalizer | 3.5.3 | MIT |
| click | 8.5.1 | BSD-3-Clause |
| click-didyoumean | 0.3.1 | MIT |
| click-plugins | 1.1.1.2 | BSD-3-Clause |
| click-repl | 0.4.1 | MIT |
| croniter | 7.0.0 | MIT |
| cryptography | 51.0.0 | Apache-2.0 OR BSD-3-Clause |
| dnspython | 2.9.2 | ISC |
| ecdsa | 0.19.2 | MIT |
| email-validator | 2.3.0 | Unlicense |
| et_xmlfile | 2.0.0 | MIT |
| fastapi | 0.136.3 | MIT |
| fastapi | 0.165.0 | MIT |
| fastapi-users | 15.0.5 | MIT |
| fastapi-users-db-sqlalchemy | 7.0.0 | MIT |
| greenlet | 3.5.4 | MIT AND PSF-2.0 |
| greenlet | 3.5.6 | MIT AND PSF-2.0 |
| h11 | 0.16.0 | MIT |
| hatchling | 1.33.0 | MIT |
| httpcore | 1.0.9 | BSD-3-Clause |
| httptools | 0.9.0 | MIT |
| httpx | 0.29.0 | BSD-3-Clause |
| idna | 3.20 | BSD-3-Clause |
| keyring | 25.7.0 | MIT |
| kombu | 5.7.0 | BSD-3-Clause |
| lxml | 6.2.1 | BSD-3-Clause |
| makefun | 1.16.0 | BSD 3-Clause |
| Mako | 1.4.3 | MIT |
| MarkupSafe | 3.0.3 | BSD-3-Clause |
| MarkupSafe | 3.0.4 | BSD-3-Clause |
| more-itertools | 11.1.0 | MIT |
| openpyxl | 3.1.5 | MIT |
| opentelemetry-api | 1.45.3 | Apache-2.0 |
| packaging | 26.2 | Apache-2.0 OR BSD-2-Clause |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| passlib | 1.9.5 | BSD-3-Clause |
| pathspec | 1.1.1 | MPL-2.0 |
| pdfminer.six | 20260107 | MIT |
| pdfplumber | 0.11.11 | MIT |
| pgvector | 0.5.1 | MIT |
| pillow | 13.0.0 | MIT-CMU |
| pip | 26.3 | MIT |
| pluggy | 1.7.0 | MIT |
| prompt_toolkit | 3.0.53 | BSD-3-Clause |
| psutil | 7.2.2 | BSD-3-Clause |
| psycopg2-binary | 2.9.13 | LGPL-2.1-or-later (with exceptions) |
| pwdlib | 0.3.0 | MIT |
| pyasn1 | 0.6.5 | BSD-2-Clause |
| pycparser | 3.12 | BSD-3-Clause |
| pydantic | 2.13.4 | MIT |
| pydantic | 2.14.4 | MIT |
| pydantic-settings | 2.16.3 | MIT |
| pydantic_core | 2.46.4 | MIT |
| pydantic_core | 2.50.5 | MIT |
| Pygments | 2.20.0 | BSD-2-Clause |
| PyJWT | 2.15.1 | MIT |
| pypdf | 7.2.0 | BSD-3-Clause |
| pypdfium2 | 5.15.2 | BSD-3-Clause, Apache-2.0, dependency licenses |
| pytesseract | 0.3.13 | Apache License 2.0 |
| python-dateutil | 2.9.0.post0 | BSD-3-Clause OR Apache-2.0 |
| python-docx | 1.2.0 | MIT |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| python-jose | 3.5.0 | MIT |
| python-multipart | 0.0.32 | Apache-2.0 |
| python-multipart | 0.0.34 | Apache-2.0 |
| pywin32 | 311 | PSF |
| PyYAML | 6.0.4 | MIT |
| redis | 7.4.1 | MIT |
| regex | 2026.11.30 | Apache-2.0 AND CNRI-Python |
| reportlab | 5.1.3 | BSD-3-Clause |
| rsa | 4.9.1 | Apache-2.0 |
| setuptools | 84.2.1 | MIT |
| six | 1.17.0 | MIT |
| soupsieve | 4.1.4 | MIT |
| SQLAlchemy | 2.0.51 | MIT |
| SQLAlchemy | 2.0.58 | MIT |
| starlette | 1.10.0 | BSD-3-Clause |
| starlette | 1.3.1 | BSD-3-Clause |
| tomlkit | 0.15.3 | MIT |
| trove-classifiers | 2026.9.21.13 | Apache-2.0 |
| typing-inspection | 0.4.2 | MIT |
| typing-inspection | 0.4.5 | MIT |
| typing_extensions | 4.16.0 | PSF-2.0 |
| tzdata | 2026.6 | Apache-2.0 |
| tzlocal | 5.4.5 | MIT |
| uvicorn | 0.55.0 | BSD-3-Clause |
| vine | 5.1.0 | BSD |
| watchfiles | 1.3.0 | MIT |
| wcwidth | 0.9.5 | MIT |
| websockets | 17.4 | BSD-3-Clause |
| wheel | 0.48.0 | MIT |

### Bundled programs and runtimes

| Component | Version | License | Evidence |
| --- | --- | --- | --- |
| postgresql | 17.10-2 | PostgreSQL | runtime-payload-lock.json postgres.version; postgres/server_license.txt |
| pgvector | 0.8.2 | PostgreSQL | runtime-payload-lock.json pgvector.tag |
| postgis | 3.6.2 | GPL-2.0-or-later | postgis.control default_version; separate add-on, see source offer |
| ollama | 0.30.10 | MIT | runtime-payload-lock.json ollama.version |
| cpython | 3.13.5 | PSF-2.0 | runtime-payload-lock.json python.url; python/LICENSE.txt |
| cpython-station | 3.12.16 | PSF-2.0 | station/media-runtime/python-runtime-provenance.json |
| ffmpeg-station | N-128227-g4811625b5f | LGPL-3.0-or-later | ffmpeg -version; station/bin/FFMPEG-LICENSE.txt (LGPL v3) |
| gstreamer | 1.28.5 | LGPL-2.1-or-later | gst-inspect-1.0 --version; dependencies/gstreamer/LICENSE-BOM.md |
| gstreamer-dependencies | - | LGPL-2.1-or-later OR Apache-2.0 OR BSD-2-Clause OR BSD-3-Clause OR MPL-2.0 OR MIT | dependencies/gstreamer/LICENSE-BOM.md (glib, libsoup, expat, ffmpeg 7.1.5, harfbuzz, libpng, nghttp2, openssl, sqlite, zlib, pango, cairo, freetype, fontconfig, fribidi, orc, pixman, pcre2, openh264, srt, rtmp) |
| tesseract | 5.5.4 | Apache-2.0 | tesseract --version; OCR/LICENSES/tesseract.txt |
| leptonica | 1.87.0 | BSD-2-Clause | tesseract --version; OCR/LICENSES/leptonica.txt |
| tessdata-fast-eng | 87416418657359cb625c412a48b6e1d6d41c29bd | Apache-2.0 | OCR/LICENSES/tessdata-fast-eng.txt |
| cactus-needle | 3.1.0 | Apache-2.0 | python/inspections/needle-upstream-model-card.md; reuse-manifest.json |
| cactus-whistle | 3.1.0 | Apache-2.0 | python/inspections/whistle-upstream-model-card.md; reuse-manifest.json |
| ctranslate2 | 4.8.1 | MIT | station/media-runtime/app-payload-manifest.json caption_pack.ctranslate2_version |
| tokenizers | 0.23.1 | Apache-2.0 | station/media-runtime/LICENSE-BOM.md |
| flatbuffers | 25.12.19 | Apache-2.0 | station/media-runtime/LICENSE-BOM.md |
| openssl | 3.5.9 | Apache-2.0 | dependencies/gstreamer/LICENSE-BOM.md; runtime-licenses/openssl.txt |
| microsoft-vc-runtime | 14.50.35719.0 | LicenseRef-Microsoft-VCRedist | runtime-licenses/microsoft-crt.txt |
| zlib | 1.3.2.1 | Zlib | dependencies/gstreamer/LICENSE-BOM.md; runtime-licenses/zlib.txt |
| libffi | - | MIT | runtime-licenses/libffi.txt |
| sqlite | 3.54.1 | Public domain | dependencies/gstreamer/LICENSE-BOM.md; runtime-licenses/sqlite.txt |
| bzip2 | 1.0.6 | bzip2-1.0.6 | dependencies/gstreamer/LICENSE-BOM.md; runtime-licenses/bzip2.txt |
| xz | - | 0BSD | runtime-licenses/xz-0BSD.txt |
| expat | 2.10.0 | MIT | dependencies/gstreamer/LICENSE-BOM.md; runtime-licenses/expat.txt |
| mpdecimal | - | BSD-2-Clause | runtime-licenses/mpdecimal.txt |

### Fonts

| Font | License | Where |
| --- | --- | --- |
| NotoSans-Regular.ttf | OFL-1.1 | `python/Lib/site-packages/townlight_runtime/NotoSans-Regular.ttf`; townlight_runtime/NotoSans-OFL.txt |
| NotoSansCJKsc-Regular.ttf | OFL-1.1 | `python/Lib/site-packages/townlight_runtime/NotoSansCJKsc-Regular.ttf`; townlight_runtime/NotoSansCJKsc-OFL.txt |
| Vera.ttf | Bitstream Vera | `python/Lib/site-packages/reportlab/fonts/Vera.ttf`; reportlab LICENSE (BSD); Bitstream Vera font license |
| VeraBd.ttf | Bitstream Vera | `python/Lib/site-packages/reportlab/fonts/VeraBd.ttf`; reportlab LICENSE (BSD); Bitstream Vera font license |
| VeraBI.ttf | Bitstream Vera | `python/Lib/site-packages/reportlab/fonts/VeraBI.ttf`; reportlab LICENSE (BSD); Bitstream Vera font license |
| VeraIt.ttf | Bitstream Vera | `python/Lib/site-packages/reportlab/fonts/VeraIt.ttf`; reportlab LICENSE (BSD); Bitstream Vera font license |

### Models

| Model | License | Evidence |
| --- | --- | --- |
| faster-whisper-large-v3 | MIT | station/media-runtime/app-payload-manifest.json caption_pack.model_directory |
| cactus-whistle | Apache-2.0 | python/inspections/whistle.cact; python/inspections/reuse-manifest.json |

The faster-whisper large-v3 weights are downloaded at first run from
`Systran/faster-whisper-large-v3` (revision `edaa852ec7e145841d8ffdb056a99866b5f0a478`).
The Cactus Whistle model and Needle engine are pinned and shipped in `python/inspections/`.
The Gemma 4 12B model is downloaded at first run and is Apache-2.0 per
`desktop/runtime/gemma4-model.json`. It is not part of this payload.
Two more models are downloaded only when an administrator turns on the local AI of the Records
request pile: `gemma4:e4b` (Gemma 4 E4B, Google) and `qwen3-embedding:0.6b`
(Qwen3-Embedding 0.6B, Alibaba Qwen). Both are Apache-2.0. They are not part of this payload.

## npm packages

`desktop/package-lock.json` lists 63 packages. The desktop app is built from
this lock file into `townlight-desktop.exe`; `node_modules` is not shipped as files.

<!-- BEGIN TOWNLIGHT NPM MANIFEST -->
- npm:@emnapi/core==1.11.1 | MIT
- npm:@emnapi/runtime==1.11.1 | MIT
- npm:@emnapi/wasi-threads==1.2.2 | MIT
- npm:@napi-rs/wasm-runtime==1.2.5 | MIT
- npm:@oxc-project/types==0.139.0 | MIT
- npm:@playwright/test==1.60.0 | Apache-2.0
- npm:@rolldown/binding-android-arm64==1.1.5 | MIT
- npm:@rolldown/binding-darwin-arm64==1.1.5 | MIT
- npm:@rolldown/binding-darwin-x64==1.1.5 | MIT
- npm:@rolldown/binding-freebsd-x64==1.1.5 | MIT
- npm:@rolldown/binding-linux-arm-gnueabihf==1.1.5 | MIT
- npm:@rolldown/binding-linux-arm64-gnu==1.1.5 | MIT
- npm:@rolldown/binding-linux-arm64-musl==1.1.5 | MIT
- npm:@rolldown/binding-linux-ppc64-gnu==1.1.5 | MIT
- npm:@rolldown/binding-linux-s390x-gnu==1.1.5 | MIT
- npm:@rolldown/binding-linux-x64-gnu==1.1.5 | MIT
- npm:@rolldown/binding-linux-x64-musl==1.1.5 | MIT
- npm:@rolldown/binding-openharmony-arm64==1.1.5 | MIT
- npm:@rolldown/binding-wasm32-wasi==1.1.5 | MIT
- npm:@rolldown/binding-win32-arm64-msvc==1.1.5 | MIT
- npm:@rolldown/binding-win32-x64-msvc==1.1.5 | MIT
- npm:@rolldown/pluginutils==1.0.1 | MIT
- npm:@tauri-apps/api==2.11.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-darwin-arm64==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-darwin-x64==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-linux-arm-gnueabihf==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-linux-arm64-gnu==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-linux-arm64-musl==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-linux-riscv64-gnu==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-linux-x64-gnu==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-linux-x64-musl==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-win32-arm64-msvc==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-win32-ia32-msvc==2.12.0 | Apache-2.0 OR MIT
- npm:@tauri-apps/cli-win32-x64-msvc==2.12.0 | Apache-2.0 OR MIT
- npm:@tybys/wasm-util==0.10.4 | MIT
- npm:detect-libc==2.1.2 | Apache-2.0
- npm:fdir==6.5.0 | MIT
- npm:fsevents==2.3.3 | MIT
- npm:fsevents==2.3.2 | MIT
- npm:lightningcss==1.32.0 | MPL-2.0
- npm:lightningcss-android-arm64==1.32.0 | MPL-2.0
- npm:lightningcss-darwin-arm64==1.32.0 | MPL-2.0
- npm:lightningcss-darwin-x64==1.32.0 | MPL-2.0
- npm:lightningcss-freebsd-x64==1.32.0 | MPL-2.0
- npm:lightningcss-linux-arm-gnueabihf==1.32.0 | MPL-2.0
- npm:lightningcss-linux-arm64-gnu==1.32.0 | MPL-2.0
- npm:lightningcss-linux-arm64-musl==1.32.0 | MPL-2.0
- npm:lightningcss-linux-x64-gnu==1.32.0 | MPL-2.0
- npm:lightningcss-linux-x64-musl==1.32.0 | MPL-2.0
- npm:lightningcss-win32-arm64-msvc==1.32.0 | MPL-2.0
- npm:lightningcss-win32-x64-msvc==1.32.0 | MPL-2.0
- npm:nanoid==3.3.18 | MIT
- npm:picocolors==1.1.1 | ISC
- npm:picomatch==4.0.7 | MIT
- npm:playwright==1.60.0 | Apache-2.0
- npm:playwright-core==1.60.0 | Apache-2.0
- npm:postcss==8.5.26 | MIT
- npm:rolldown==1.1.5 | MIT
- npm:source-map-js==1.2.2 | BSD-3-Clause
- npm:tinyglobby==0.2.17 | MIT
- npm:tslib==2.8.1 | 0BSD
- npm:vite==8.1.6 | MIT
<!-- END TOWNLIGHT NPM MANIFEST -->

npm package count: 63

| Package | Version | License |
| --- | --- | --- |
| @emnapi/core | 1.11.1 | MIT |
| @emnapi/runtime | 1.11.1 | MIT |
| @emnapi/wasi-threads | 1.2.2 | MIT |
| @napi-rs/wasm-runtime | 1.2.5 | MIT |
| @oxc-project/types | 0.139.0 | MIT |
| @playwright/test | 1.60.0 | Apache-2.0 |
| @rolldown/binding-android-arm64 | 1.1.5 | MIT |
| @rolldown/binding-darwin-arm64 | 1.1.5 | MIT |
| @rolldown/binding-darwin-x64 | 1.1.5 | MIT |
| @rolldown/binding-freebsd-x64 | 1.1.5 | MIT |
| @rolldown/binding-linux-arm-gnueabihf | 1.1.5 | MIT |
| @rolldown/binding-linux-arm64-gnu | 1.1.5 | MIT |
| @rolldown/binding-linux-arm64-musl | 1.1.5 | MIT |
| @rolldown/binding-linux-ppc64-gnu | 1.1.5 | MIT |
| @rolldown/binding-linux-s390x-gnu | 1.1.5 | MIT |
| @rolldown/binding-linux-x64-gnu | 1.1.5 | MIT |
| @rolldown/binding-linux-x64-musl | 1.1.5 | MIT |
| @rolldown/binding-openharmony-arm64 | 1.1.5 | MIT |
| @rolldown/binding-wasm32-wasi | 1.1.5 | MIT |
| @rolldown/binding-win32-arm64-msvc | 1.1.5 | MIT |
| @rolldown/binding-win32-x64-msvc | 1.1.5 | MIT |
| @rolldown/pluginutils | 1.0.1 | MIT |
| @tauri-apps/api | 2.11.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-darwin-arm64 | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-darwin-x64 | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-linux-arm-gnueabihf | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-linux-arm64-gnu | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-linux-arm64-musl | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-linux-riscv64-gnu | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-linux-x64-gnu | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-linux-x64-musl | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-win32-arm64-msvc | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-win32-ia32-msvc | 2.12.0 | Apache-2.0 OR MIT |
| @tauri-apps/cli-win32-x64-msvc | 2.12.0 | Apache-2.0 OR MIT |
| @tybys/wasm-util | 0.10.4 | MIT |
| detect-libc | 2.1.2 | Apache-2.0 |
| fdir | 6.5.0 | MIT |
| fsevents | 2.3.3 | MIT |
| fsevents | 2.3.2 | MIT |
| lightningcss | 1.32.0 | MPL-2.0 |
| lightningcss-android-arm64 | 1.32.0 | MPL-2.0 |
| lightningcss-darwin-arm64 | 1.32.0 | MPL-2.0 |
| lightningcss-darwin-x64 | 1.32.0 | MPL-2.0 |
| lightningcss-freebsd-x64 | 1.32.0 | MPL-2.0 |
| lightningcss-linux-arm-gnueabihf | 1.32.0 | MPL-2.0 |
| lightningcss-linux-arm64-gnu | 1.32.0 | MPL-2.0 |
| lightningcss-linux-arm64-musl | 1.32.0 | MPL-2.0 |
| lightningcss-linux-x64-gnu | 1.32.0 | MPL-2.0 |
| lightningcss-linux-x64-musl | 1.32.0 | MPL-2.0 |
| lightningcss-win32-arm64-msvc | 1.32.0 | MPL-2.0 |
| lightningcss-win32-x64-msvc | 1.32.0 | MPL-2.0 |
| nanoid | 3.3.18 | MIT |
| picocolors | 1.1.1 | ISC |
| picomatch | 4.0.7 | MIT |
| playwright | 1.60.0 | Apache-2.0 |
| playwright-core | 1.60.0 | Apache-2.0 |
| postcss | 8.5.26 | MIT |
| rolldown | 1.1.5 | MIT |
| source-map-js | 1.2.2 | BSD-3-Clause |
| tinyglobby | 0.2.17 | MIT |
| tslib | 2.8.1 | 0BSD |
| vite | 8.1.6 | MIT |

## Rust crates

`desktop/src-tauri/Cargo.lock` lists 513 packages. The first-party
`townlight-desktop` crate is excluded; the other
512 crates are resolved by the lock that built `townlight-desktop.exe`. Licenses
are read from the `Cargo.toml` inside each `.crate` archive that the lock resolved.

<!-- BEGIN TOWNLIGHT RUST MANIFEST -->
- rust:adler2==2.0.1 | 0BSD OR MIT OR Apache-2.0
- rust:aead==0.5.2 | MIT OR Apache-2.0
- rust:aes==0.8.4 | MIT OR Apache-2.0
- rust:aes-gcm==0.10.3 | Apache-2.0 OR MIT
- rust:aho-corasick==1.1.4 | Unlicense OR MIT
- rust:alloc-no-stdlib==2.0.4 | BSD-3-Clause
- rust:alloc-stdlib==0.2.2 | BSD-3-Clause
- rust:android_system_properties==0.1.5 | MIT/Apache-2.0
- rust:anyhow==1.0.102 | MIT OR Apache-2.0
- rust:argon2==0.5.3 | MIT OR Apache-2.0
- rust:async-broadcast==0.7.2 | MIT OR Apache-2.0
- rust:async-channel==2.5.0 | Apache-2.0 OR MIT
- rust:async-executor==1.14.0 | Apache-2.0 OR MIT
- rust:async-io==2.6.0 | Apache-2.0 OR MIT
- rust:async-lock==3.4.2 | Apache-2.0 OR MIT
- rust:async-process==2.5.0 | Apache-2.0 OR MIT
- rust:async-recursion==1.1.1 | MIT OR Apache-2.0
- rust:async-signal==0.2.14 | Apache-2.0 OR MIT
- rust:async-task==4.7.1 | Apache-2.0 OR MIT
- rust:async-trait==0.1.89 | MIT OR Apache-2.0
- rust:atk==0.18.2 | MIT
- rust:atk-sys==0.18.2 | MIT
- rust:atomic-waker==1.1.2 | Apache-2.0 OR MIT
- rust:autocfg==1.5.1 | Apache-2.0 OR MIT
- rust:base64==0.21.7 | MIT OR Apache-2.0
- rust:base64==0.22.1 | MIT OR Apache-2.0
- rust:base64ct==1.8.3 | Apache-2.0 OR MIT
- rust:bit-set==0.8.0 | Apache-2.0 OR MIT
- rust:bit-vec==0.8.0 | Apache-2.0 OR MIT
- rust:bitflags==1.3.2 | MIT/Apache-2.0
- rust:bitflags==2.13.0 | MIT OR Apache-2.0
- rust:blake2==0.10.6 | MIT OR Apache-2.0
- rust:block-buffer==0.10.4 | MIT OR Apache-2.0
- rust:block2==0.6.2 | MIT
- rust:blocking==1.6.2 | Apache-2.0 OR MIT
- rust:brotli==8.0.3 | BSD-3-Clause AND MIT
- rust:brotli-decompressor==5.0.1 | BSD-3-Clause/MIT
- rust:bs58==0.5.1 | MIT/Apache-2.0
- rust:bumpalo==3.20.3 | MIT OR Apache-2.0
- rust:bytemuck==1.25.0 | Zlib OR Apache-2.0 OR MIT
- rust:byteorder==1.5.0 | Unlicense OR MIT
- rust:bytes==1.11.1 | MIT
- rust:cairo-rs==0.18.5 | MIT
- rust:cairo-sys-rs==0.18.2 | MIT
- rust:camino==1.2.2 | MIT OR Apache-2.0
- rust:cargo-platform==0.1.9 | MIT OR Apache-2.0
- rust:cargo_metadata==0.19.2 | MIT
- rust:cargo_toml==0.22.3 | Apache-2.0 OR MIT
- rust:cc==1.2.64 | MIT OR Apache-2.0
- rust:cesu8==1.1.0 | Apache-2.0/MIT
- rust:cfb==0.7.3 | MIT
- rust:cfg-expr==0.15.8 | MIT OR Apache-2.0
- rust:cfg-if==1.0.4 | MIT OR Apache-2.0
- rust:chrono==0.4.45 | MIT OR Apache-2.0
- rust:cipher==0.4.4 | MIT OR Apache-2.0
- rust:combine==4.6.7 | MIT
- rust:concurrent-queue==2.5.0 | Apache-2.0 OR MIT
- rust:cookie==0.18.1 | MIT OR Apache-2.0
- rust:core-foundation==0.10.1 | MIT OR Apache-2.0
- rust:core-foundation-sys==0.8.7 | MIT OR Apache-2.0
- rust:core-graphics==0.25.0 | MIT OR Apache-2.0
- rust:core-graphics-types==0.2.0 | MIT OR Apache-2.0
- rust:cpufeatures==0.2.17 | MIT OR Apache-2.0
- rust:crc32fast==1.5.0 | MIT OR Apache-2.0
- rust:crossbeam-channel==0.5.15 | MIT OR Apache-2.0
- rust:crossbeam-utils==0.8.21 | MIT OR Apache-2.0
- rust:crypto-common==0.1.7 | MIT OR Apache-2.0
- rust:cssparser==0.36.0 | MPL-2.0
- rust:cssparser-macros==0.6.1 | MPL-2.0
- rust:ctor==0.8.0 | Apache-2.0 OR MIT
- rust:ctor-proc-macro==0.0.7 | Apache-2.0 OR MIT
- rust:ctr==0.9.2 | MIT OR Apache-2.0
- rust:darling==0.23.0 | MIT
- rust:darling_core==0.23.0 | MIT
- rust:darling_macro==0.23.0 | MIT
- rust:dbus==0.9.11 | Apache-2.0/MIT
- rust:deranged==0.5.8 | MIT OR Apache-2.0
- rust:derive_more==2.1.1 | MIT
- rust:derive_more-impl==2.1.1 | MIT
- rust:digest==0.10.7 | MIT OR Apache-2.0
- rust:dirs==6.0.0 | MIT OR Apache-2.0
- rust:dirs-sys==0.5.0 | MIT OR Apache-2.0
- rust:dispatch2==0.3.1 | Zlib OR Apache-2.0 OR MIT
- rust:displaydoc==0.2.6 | MIT OR Apache-2.0
- rust:dlib==0.5.3 | MIT
- rust:dlopen2==0.8.2 | MIT
- rust:dlopen2_derive==0.4.3 | MIT
- rust:dom_query==0.27.0 | MIT
- rust:downcast-rs==1.2.1 | MIT/Apache-2.0
- rust:dpi==0.1.2 | Apache-2.0 AND MIT
- rust:dtoa==1.0.11 | MIT OR Apache-2.0
- rust:dtoa-short==0.3.5 | MPL-2.0
- rust:dtor==0.3.0 | Apache-2.0 OR MIT
- rust:dtor-proc-macro==0.0.6 | Apache-2.0 OR MIT
- rust:dunce==1.0.5 | CC0-1.0 OR MIT-0 OR Apache-2.0
- rust:dyn-clone==1.0.20 | MIT OR Apache-2.0
- rust:embed-resource==3.0.9 | MIT
- rust:embed_plist==1.2.2 | MIT OR Apache-2.0
- rust:endi==1.1.1 | MIT
- rust:enumflags2==0.7.12 | MIT OR Apache-2.0
- rust:enumflags2_derive==0.7.12 | MIT OR Apache-2.0
- rust:equivalent==1.0.2 | Apache-2.0 OR MIT
- rust:erased-serde==0.4.10 | MIT OR Apache-2.0
- rust:errno==0.3.14 | MIT OR Apache-2.0
- rust:event-listener==5.4.1 | Apache-2.0 OR MIT
- rust:event-listener-strategy==0.5.4 | Apache-2.0 OR MIT
- rust:fastrand==2.4.1 | Apache-2.0 OR MIT
- rust:fdeflate==0.3.7 | MIT OR Apache-2.0
- rust:field-offset==0.3.6 | MIT OR Apache-2.0
- rust:find-msvc-tools==0.1.9 | MIT OR Apache-2.0
- rust:flate2==1.1.9 | MIT OR Apache-2.0
- rust:fnv==1.0.7 | Apache-2.0 / MIT
- rust:foldhash==0.1.5 | Zlib
- rust:foldhash==0.2.0 | Zlib
- rust:foreign-types==0.3.2 | MIT/Apache-2.0
- rust:foreign-types==0.5.0 | MIT/Apache-2.0
- rust:foreign-types-macros==0.2.3 | MIT/Apache-2.0
- rust:foreign-types-shared==0.1.1 | MIT/Apache-2.0
- rust:foreign-types-shared==0.3.1 | MIT/Apache-2.0
- rust:form_urlencoded==1.2.2 | MIT OR Apache-2.0
- rust:futures-channel==0.3.32 | MIT OR Apache-2.0
- rust:futures-core==0.3.32 | MIT OR Apache-2.0
- rust:futures-executor==0.3.32 | MIT OR Apache-2.0
- rust:futures-io==0.3.32 | MIT OR Apache-2.0
- rust:futures-lite==2.6.1 | Apache-2.0 OR MIT
- rust:futures-macro==0.3.32 | MIT OR Apache-2.0
- rust:futures-sink==0.3.32 | MIT OR Apache-2.0
- rust:futures-task==0.3.32 | MIT OR Apache-2.0
- rust:futures-util==0.3.32 | MIT OR Apache-2.0
- rust:gdk==0.18.2 | MIT
- rust:gdk-pixbuf==0.18.5 | MIT
- rust:gdk-pixbuf-sys==0.18.0 | MIT
- rust:gdk-sys==0.18.2 | MIT
- rust:gdkwayland-sys==0.18.2 | MIT
- rust:gdkx11==0.18.2 | MIT
- rust:gdkx11-sys==0.18.2 | MIT
- rust:generic-array==0.14.7 | MIT
- rust:getrandom==0.2.17 | MIT OR Apache-2.0
- rust:getrandom==0.3.4 | MIT OR Apache-2.0
- rust:getrandom==0.4.2 | MIT OR Apache-2.0
- rust:ghash==0.5.1 | Apache-2.0 OR MIT
- rust:gio==0.18.4 | MIT
- rust:gio-sys==0.18.1 | MIT
- rust:glib==0.18.5 | MIT
- rust:glib-macros==0.18.5 | MIT
- rust:glib-sys==0.18.1 | MIT
- rust:glob==0.3.3 | MIT OR Apache-2.0
- rust:gobject-sys==0.18.0 | MIT
- rust:gtk==0.18.2 | MIT
- rust:gtk-sys==0.18.2 | MIT
- rust:gtk3-macros==0.18.2 | MIT
- rust:hashbrown==0.12.3 | MIT OR Apache-2.0
- rust:hashbrown==0.15.5 | MIT OR Apache-2.0
- rust:hashbrown==0.17.1 | MIT OR Apache-2.0
- rust:heck==0.4.1 | MIT OR Apache-2.0
- rust:heck==0.5.0 | MIT OR Apache-2.0
- rust:hermit-abi==0.5.2 | MIT OR Apache-2.0
- rust:hex==0.4.3 | MIT OR Apache-2.0
- rust:html5ever==0.38.0 | MIT OR Apache-2.0
- rust:http==1.4.2 | MIT OR Apache-2.0
- rust:http-body==1.0.1 | MIT
- rust:http-body-util==0.1.3 | MIT
- rust:httparse==1.10.1 | MIT OR Apache-2.0
- rust:hyper==1.10.1 | MIT
- rust:hyper-tls==0.6.0 | MIT/Apache-2.0
- rust:hyper-util==0.1.20 | MIT
- rust:iana-time-zone==0.1.65 | MIT OR Apache-2.0
- rust:iana-time-zone-haiku==0.1.2 | MIT OR Apache-2.0
- rust:ico==0.5.0 | MIT
- rust:icu_collections==2.2.0 | Unicode-3.0
- rust:icu_locale_core==2.2.0 | Unicode-3.0
- rust:icu_normalizer==2.2.0 | Unicode-3.0
- rust:icu_normalizer_data==2.2.0 | Unicode-3.0
- rust:icu_properties==2.2.0 | Unicode-3.0
- rust:icu_properties_data==2.2.0 | Unicode-3.0
- rust:icu_provider==2.2.0 | Unicode-3.0
- rust:id-arena==2.3.0 | MIT/Apache-2.0
- rust:ident_case==1.0.1 | MIT/Apache-2.0
- rust:idna==1.1.0 | MIT OR Apache-2.0
- rust:idna_adapter==1.2.2 | Apache-2.0 OR MIT
- rust:indexmap==1.9.3 | Apache-2.0 OR MIT
- rust:indexmap==2.14.0 | Apache-2.0 OR MIT
- rust:infer==0.19.0 | MIT
- rust:inout==0.1.4 | MIT OR Apache-2.0
- rust:ipnet==2.12.0 | MIT OR Apache-2.0
- rust:itoa==1.0.18 | MIT OR Apache-2.0
- rust:javascriptcore-rs==1.1.2 | MIT
- rust:javascriptcore-rs-sys==1.1.1 | MIT
- rust:jni==0.21.1 | MIT/Apache-2.0
- rust:jni-sys==0.3.1 | MIT OR Apache-2.0
- rust:jni-sys==0.4.1 | MIT OR Apache-2.0
- rust:jni-sys-macros==0.4.1 | MIT OR Apache-2.0
- rust:js-sys==0.3.102 | MIT OR Apache-2.0
- rust:json-patch==3.0.1 | MIT/Apache-2.0
- rust:jsonptr==0.6.3 | MIT OR Apache-2.0
- rust:keyboard-types==0.7.0 | MIT OR Apache-2.0
- rust:leb128fmt==0.1.0 | MIT OR Apache-2.0
- rust:libappindicator==0.9.0 | Apache-2.0 OR MIT
- rust:libappindicator-sys==0.9.0 | Apache-2.0 OR MIT
- rust:libc==0.2.186 | MIT OR Apache-2.0
- rust:libdbus-sys==0.2.7 | Apache-2.0/MIT
- rust:libloading==0.7.4 | ISC
- rust:libredox==0.1.17 | MIT
- rust:linux-raw-sys==0.12.1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:litemap==0.8.2 | Unicode-3.0
- rust:lock_api==0.4.14 | MIT OR Apache-2.0
- rust:log==0.4.32 | MIT OR Apache-2.0
- rust:markup5ever==0.38.0 | MIT OR Apache-2.0
- rust:memchr==2.8.2 | Unlicense OR MIT
- rust:memoffset==0.9.1 | MIT
- rust:mime==0.3.17 | MIT OR Apache-2.0
- rust:miniz_oxide==0.8.9 | MIT OR Zlib OR Apache-2.0
- rust:mio==1.2.1 | MIT
- rust:muda==0.19.2 | Apache-2.0 OR MIT
- rust:native-tls==0.2.18 | MIT OR Apache-2.0
- rust:ndk==0.9.0 | MIT OR Apache-2.0
- rust:ndk-sys==0.6.0+11769913 | MIT OR Apache-2.0
- rust:new_debug_unreachable==1.0.6 | MIT
- rust:num-conv==0.2.2 | MIT OR Apache-2.0
- rust:num-traits==0.2.19 | MIT OR Apache-2.0
- rust:num_enum==0.7.6 | BSD-3-Clause OR MIT OR Apache-2.0
- rust:num_enum_derive==0.7.6 | BSD-3-Clause OR MIT OR Apache-2.0
- rust:objc2==0.6.4 | MIT
- rust:objc2-app-kit==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-cloud-kit==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-core-data==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-core-foundation==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-core-graphics==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-core-image==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-core-location==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-core-text==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-encode==4.1.0 | MIT
- rust:objc2-exception-helper==0.1.1 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-foundation==0.3.2 | MIT
- rust:objc2-io-surface==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-quartz-core==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-ui-kit==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-user-notifications==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:objc2-web-kit==0.3.2 | Zlib OR Apache-2.0 OR MIT
- rust:once_cell==1.21.4 | MIT OR Apache-2.0
- rust:opaque-debug==0.3.1 | MIT OR Apache-2.0
- rust:openssl==0.10.82 | Apache-2.0
- rust:openssl-macros==0.1.1 | MIT/Apache-2.0
- rust:openssl-probe==0.2.2 | MIT OR Apache-2.0
- rust:openssl-sys==0.9.118 | MIT
- rust:option-ext==0.2.0 | MPL-2.0
- rust:ordered-stream==0.2.0 | MIT OR Apache-2.0
- rust:pango==0.18.3 | MIT
- rust:pango-sys==0.18.0 | MIT
- rust:parking==2.2.1 | Apache-2.0 OR MIT
- rust:parking_lot==0.12.5 | MIT OR Apache-2.0
- rust:parking_lot_core==0.9.12 | MIT OR Apache-2.0
- rust:password-hash==0.5.0 | MIT OR Apache-2.0
- rust:percent-encoding==2.3.2 | MIT OR Apache-2.0
- rust:phf==0.13.1 | MIT
- rust:phf_codegen==0.13.1 | MIT
- rust:phf_generator==0.13.1 | MIT
- rust:phf_macros==0.13.1 | MIT
- rust:phf_shared==0.13.1 | MIT
- rust:pin-project-lite==0.2.17 | Apache-2.0 OR MIT
- rust:piper==0.2.5 | MIT OR Apache-2.0
- rust:pkg-config==0.3.33 | MIT OR Apache-2.0
- rust:plist==1.9.0 | MIT
- rust:png==0.17.16 | MIT OR Apache-2.0
- rust:png==0.18.1 | MIT OR Apache-2.0
- rust:polling==3.11.0 | Apache-2.0 OR MIT
- rust:pollster==0.4.0 | Apache-2.0/MIT
- rust:polyval==0.6.2 | Apache-2.0 OR MIT
- rust:potential_utf==0.1.5 | Unicode-3.0
- rust:powerfmt==0.2.0 | MIT OR Apache-2.0
- rust:precomputed-hash==0.1.1 | MIT
- rust:prettyplease==0.2.37 | MIT OR Apache-2.0
- rust:proc-macro-crate==1.3.1 | MIT OR Apache-2.0
- rust:proc-macro-crate==2.0.2 | MIT OR Apache-2.0
- rust:proc-macro-crate==3.5.0 | MIT OR Apache-2.0
- rust:proc-macro-error==1.0.4 | MIT OR Apache-2.0
- rust:proc-macro-error-attr==1.0.4 | MIT OR Apache-2.0
- rust:proc-macro2==1.0.106 | MIT OR Apache-2.0
- rust:quick-xml==0.39.4 | MIT
- rust:quote==1.0.45 | MIT OR Apache-2.0
- rust:r-efi==5.3.0 | MIT OR Apache-2.0 OR LGPL-2.1-or-later
- rust:r-efi==6.0.0 | MIT OR Apache-2.0 OR LGPL-2.1-or-later
- rust:rand_core==0.6.4 | MIT OR Apache-2.0
- rust:raw-window-handle==0.6.2 | MIT OR Apache-2.0 OR Zlib
- rust:redox_syscall==0.5.18 | MIT
- rust:redox_users==0.5.2 | MIT
- rust:ref-cast==1.0.25 | MIT OR Apache-2.0
- rust:ref-cast-impl==1.0.25 | MIT OR Apache-2.0
- rust:regex==1.12.4 | MIT OR Apache-2.0
- rust:regex-automata==0.4.14 | MIT OR Apache-2.0
- rust:regex-syntax==0.8.11 | MIT OR Apache-2.0
- rust:reqwest==0.13.4 | MIT OR Apache-2.0
- rust:rfd==0.17.2 | MIT
- rust:rustc-hash==2.1.2 | Apache-2.0 OR MIT
- rust:rustc_version==0.4.1 | MIT OR Apache-2.0
- rust:rustix==1.1.4 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:rustls-pki-types==1.16.0 | MIT OR Apache-2.0
- rust:rustversion==1.0.22 | MIT OR Apache-2.0
- rust:same-file==1.0.6 | Unlicense/MIT
- rust:schannel==0.1.30 | MIT
- rust:schemars==0.8.22 | MIT
- rust:schemars==0.9.0 | MIT
- rust:schemars==1.2.1 | MIT
- rust:schemars_derive==0.8.22 | MIT
- rust:scoped-tls==1.0.1 | MIT/Apache-2.0
- rust:scopeguard==1.2.0 | MIT OR Apache-2.0
- rust:security-framework==3.7.0 | MIT OR Apache-2.0
- rust:security-framework-sys==2.17.0 | MIT OR Apache-2.0
- rust:selectors==0.36.1 | MPL-2.0
- rust:semver==1.0.28 | MIT OR Apache-2.0
- rust:serde==1.0.228 | MIT OR Apache-2.0
- rust:serde-untagged==0.1.9 | MIT OR Apache-2.0
- rust:serde_core==1.0.228 | MIT OR Apache-2.0
- rust:serde_derive==1.0.228 | MIT OR Apache-2.0
- rust:serde_derive_internals==0.29.1 | MIT OR Apache-2.0
- rust:serde_json==1.0.150 | MIT OR Apache-2.0
- rust:serde_repr==0.1.20 | MIT OR Apache-2.0
- rust:serde_spanned==0.6.9 | MIT OR Apache-2.0
- rust:serde_spanned==1.1.1 | MIT OR Apache-2.0
- rust:serde_with==3.21.0 | MIT OR Apache-2.0
- rust:serde_with_macros==3.21.0 | MIT OR Apache-2.0
- rust:serialize-to-javascript==0.1.2 | MIT OR Apache-2.0
- rust:serialize-to-javascript-impl==0.1.2 | MIT OR Apache-2.0
- rust:servo_arc==0.4.3 | MIT OR Apache-2.0
- rust:sha2==0.10.9 | MIT OR Apache-2.0
- rust:shlex==2.0.1 | MIT OR Apache-2.0
- rust:signal-hook-registry==1.4.8 | MIT OR Apache-2.0
- rust:simd-adler32==0.3.9 | MIT
- rust:siphasher==1.0.3 | MIT/Apache-2.0
- rust:slab==0.4.12 | MIT
- rust:smallvec==1.15.2 | MIT OR Apache-2.0
- rust:socket2==0.6.4 | MIT OR Apache-2.0
- rust:softbuffer==0.4.8 | MIT OR Apache-2.0
- rust:soup3==0.5.0 | MIT
- rust:soup3-sys==0.5.0 | MIT
- rust:stable_deref_trait==1.2.1 | MIT OR Apache-2.0
- rust:string_cache==0.9.0 | MIT OR Apache-2.0
- rust:string_cache_codegen==0.6.1 | MIT OR Apache-2.0
- rust:strsim==0.11.1 | MIT
- rust:subtle==2.6.1 | BSD-3-Clause
- rust:swift-rs==1.0.7 | MIT OR Apache-2.0
- rust:syn==1.0.109 | MIT OR Apache-2.0
- rust:syn==2.0.117 | MIT OR Apache-2.0
- rust:sync_wrapper==1.0.2 | Apache-2.0
- rust:synstructure==0.13.2 | MIT
- rust:system-deps==6.2.2 | MIT OR Apache-2.0
- rust:tao==0.35.3 | Apache-2.0
- rust:tao-macros==0.1.3 | MIT OR Apache-2.0
- rust:target-lexicon==0.12.16 | Apache-2.0 WITH LLVM-exception
- rust:tauri==2.11.2 | Apache-2.0 OR MIT
- rust:tauri-build==2.6.2 | Apache-2.0 OR MIT
- rust:tauri-codegen==2.6.2 | Apache-2.0 OR MIT
- rust:tauri-macros==2.6.2 | Apache-2.0 OR MIT
- rust:tauri-plugin-single-instance==2.4.2 | Apache-2.0 OR MIT
- rust:tauri-runtime==2.11.2 | Apache-2.0 OR MIT
- rust:tauri-runtime-wry==2.11.2 | Apache-2.0 OR MIT
- rust:tauri-utils==2.9.2 | Apache-2.0 OR MIT
- rust:tauri-winres==0.3.6 | MIT
- rust:tempfile==3.27.0 | MIT OR Apache-2.0
- rust:tendril==0.5.0 | MIT OR Apache-2.0
- rust:thiserror==1.0.69 | MIT OR Apache-2.0
- rust:thiserror==2.0.18 | MIT OR Apache-2.0
- rust:thiserror-impl==1.0.69 | MIT OR Apache-2.0
- rust:thiserror-impl==2.0.18 | MIT OR Apache-2.0
- rust:time==0.3.47 | MIT OR Apache-2.0
- rust:time-core==0.1.8 | MIT OR Apache-2.0
- rust:time-macros==0.2.27 | MIT OR Apache-2.0
- rust:tinystr==0.8.3 | Unicode-3.0
- rust:tinyvec==1.11.0 | Zlib OR Apache-2.0 OR MIT
- rust:tinyvec_macros==0.1.1 | MIT OR Apache-2.0 OR Zlib
- rust:tokio==1.52.3 | MIT
- rust:tokio-native-tls==0.3.1 | MIT
- rust:tokio-util==0.7.18 | MIT
- rust:toml==0.8.2 | MIT OR Apache-2.0
- rust:toml==0.9.12+spec-1.1.0 | MIT OR Apache-2.0
- rust:toml==1.1.2+spec-1.1.0 | MIT OR Apache-2.0
- rust:toml_datetime==0.6.3 | MIT OR Apache-2.0
- rust:toml_datetime==0.7.5+spec-1.1.0 | MIT OR Apache-2.0
- rust:toml_datetime==1.1.1+spec-1.1.0 | MIT OR Apache-2.0
- rust:toml_edit==0.19.15 | MIT OR Apache-2.0
- rust:toml_edit==0.20.2 | MIT OR Apache-2.0
- rust:toml_edit==0.25.12+spec-1.1.0 | MIT OR Apache-2.0
- rust:toml_parser==1.1.2+spec-1.1.0 | MIT OR Apache-2.0
- rust:toml_writer==1.1.1+spec-1.1.0 | MIT OR Apache-2.0
- rust:tower==0.5.3 | MIT
- rust:tower-http==0.6.11 | MIT
- rust:tower-layer==0.3.3 | MIT
- rust:tower-service==0.3.3 | MIT
- rust:tracing==0.1.44 | MIT
- rust:tracing-attributes==0.1.31 | MIT
- rust:tracing-core==0.1.36 | MIT
- rust:tray-icon==0.23.1 | MIT OR Apache-2.0
- rust:try-lock==0.2.5 | MIT
- rust:typeid==1.0.3 | MIT OR Apache-2.0
- rust:typenum==1.20.1 | MIT OR Apache-2.0
- rust:uds_windows==1.2.1 | MIT
- rust:unic-char-property==0.9.0 | MIT/Apache-2.0
- rust:unic-char-range==0.9.0 | MIT/Apache-2.0
- rust:unic-common==0.9.0 | MIT/Apache-2.0
- rust:unic-ucd-ident==0.9.0 | MIT/Apache-2.0
- rust:unic-ucd-version==0.9.0 | MIT/Apache-2.0
- rust:unicode-ident==1.0.24 | (MIT OR Apache-2.0) AND Unicode-3.0
- rust:unicode-segmentation==1.13.3 | MIT OR Apache-2.0
- rust:unicode-xid==0.2.6 | MIT OR Apache-2.0
- rust:universal-hash==0.5.1 | MIT OR Apache-2.0
- rust:url==2.5.8 | MIT OR Apache-2.0
- rust:urlpattern==0.3.0 | MIT
- rust:utf-8==0.7.6 | MIT OR Apache-2.0
- rust:utf8_iter==1.0.4 | Apache-2.0 OR MIT
- rust:uuid==1.23.3 | Apache-2.0 OR MIT
- rust:vcpkg==0.2.15 | MIT/Apache-2.0
- rust:version-compare==0.2.1 | MIT
- rust:version_check==0.9.5 | MIT/Apache-2.0
- rust:vswhom==0.1.0 | MIT
- rust:vswhom-sys==0.1.3 | MIT
- rust:walkdir==2.5.0 | Unlicense/MIT
- rust:want==0.3.1 | MIT
- rust:wasi==0.11.1+wasi-snapshot-preview1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wasip2==1.0.4+wasi-0.2.12 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wasip3==0.4.0+wasi-0.3.0-rc-2026-01-06 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wasm-bindgen==0.2.125 | MIT OR Apache-2.0
- rust:wasm-bindgen-futures==0.4.75 | MIT OR Apache-2.0
- rust:wasm-bindgen-macro==0.2.125 | MIT OR Apache-2.0
- rust:wasm-bindgen-macro-support==0.2.125 | MIT OR Apache-2.0
- rust:wasm-bindgen-shared==0.2.125 | MIT OR Apache-2.0
- rust:wasm-encoder==0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wasm-metadata==0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wasm-streams==0.5.0 | MIT OR Apache-2.0
- rust:wasmparser==0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wayland-backend==0.3.15 | MIT
- rust:wayland-client==0.31.14 | MIT
- rust:wayland-protocols==0.32.12 | MIT
- rust:wayland-scanner==0.31.10 | MIT
- rust:wayland-sys==0.31.11 | MIT
- rust:web-sys==0.3.102 | MIT OR Apache-2.0
- rust:web_atoms==0.2.4 | MIT OR Apache-2.0
- rust:webkit2gtk==2.0.2 | MIT
- rust:webkit2gtk-sys==2.0.2 | MIT
- rust:webview2-com==0.38.2 | MIT
- rust:webview2-com-macros==0.8.1 | MIT
- rust:webview2-com-sys==0.38.2 | MIT
- rust:winapi==0.3.9 | MIT/Apache-2.0
- rust:winapi-i686-pc-windows-gnu==0.4.0 | MIT/Apache-2.0
- rust:winapi-util==0.1.11 | Unlicense OR MIT
- rust:winapi-x86_64-pc-windows-gnu==0.4.0 | MIT/Apache-2.0
- rust:window-vibrancy==0.6.0 | Apache-2.0 OR MIT
- rust:windows==0.61.3 | MIT OR Apache-2.0
- rust:windows-collections==0.2.0 | MIT OR Apache-2.0
- rust:windows-core==0.61.2 | MIT OR Apache-2.0
- rust:windows-core==0.62.2 | MIT OR Apache-2.0
- rust:windows-future==0.2.1 | MIT OR Apache-2.0
- rust:windows-implement==0.60.2 | MIT OR Apache-2.0
- rust:windows-interface==0.59.3 | MIT OR Apache-2.0
- rust:windows-link==0.1.3 | MIT OR Apache-2.0
- rust:windows-link==0.2.1 | MIT OR Apache-2.0
- rust:windows-numerics==0.2.0 | MIT OR Apache-2.0
- rust:windows-result==0.3.4 | MIT OR Apache-2.0
- rust:windows-result==0.4.1 | MIT OR Apache-2.0
- rust:windows-strings==0.4.2 | MIT OR Apache-2.0
- rust:windows-strings==0.5.1 | MIT OR Apache-2.0
- rust:windows-sys==0.45.0 | MIT OR Apache-2.0
- rust:windows-sys==0.59.0 | MIT OR Apache-2.0
- rust:windows-sys==0.60.2 | MIT OR Apache-2.0
- rust:windows-sys==0.61.2 | MIT OR Apache-2.0
- rust:windows-targets==0.42.2 | MIT OR Apache-2.0
- rust:windows-targets==0.52.6 | MIT OR Apache-2.0
- rust:windows-targets==0.53.5 | MIT OR Apache-2.0
- rust:windows-threading==0.1.0 | MIT OR Apache-2.0
- rust:windows-version==0.1.7 | MIT OR Apache-2.0
- rust:windows_aarch64_gnullvm==0.42.2 | MIT OR Apache-2.0
- rust:windows_aarch64_gnullvm==0.52.6 | MIT OR Apache-2.0
- rust:windows_aarch64_gnullvm==0.53.1 | MIT OR Apache-2.0
- rust:windows_aarch64_msvc==0.42.2 | MIT OR Apache-2.0
- rust:windows_aarch64_msvc==0.52.6 | MIT OR Apache-2.0
- rust:windows_aarch64_msvc==0.53.1 | MIT OR Apache-2.0
- rust:windows_i686_gnu==0.42.2 | MIT OR Apache-2.0
- rust:windows_i686_gnu==0.52.6 | MIT OR Apache-2.0
- rust:windows_i686_gnu==0.53.1 | MIT OR Apache-2.0
- rust:windows_i686_gnullvm==0.52.6 | MIT OR Apache-2.0
- rust:windows_i686_gnullvm==0.53.1 | MIT OR Apache-2.0
- rust:windows_i686_msvc==0.42.2 | MIT OR Apache-2.0
- rust:windows_i686_msvc==0.52.6 | MIT OR Apache-2.0
- rust:windows_i686_msvc==0.53.1 | MIT OR Apache-2.0
- rust:windows_x86_64_gnu==0.42.2 | MIT OR Apache-2.0
- rust:windows_x86_64_gnu==0.52.6 | MIT OR Apache-2.0
- rust:windows_x86_64_gnu==0.53.1 | MIT OR Apache-2.0
- rust:windows_x86_64_gnullvm==0.42.2 | MIT OR Apache-2.0
- rust:windows_x86_64_gnullvm==0.52.6 | MIT OR Apache-2.0
- rust:windows_x86_64_gnullvm==0.53.1 | MIT OR Apache-2.0
- rust:windows_x86_64_msvc==0.42.2 | MIT OR Apache-2.0
- rust:windows_x86_64_msvc==0.52.6 | MIT OR Apache-2.0
- rust:windows_x86_64_msvc==0.53.1 | MIT OR Apache-2.0
- rust:winnow==0.5.40 | MIT
- rust:winnow==0.7.15 | MIT
- rust:winnow==1.0.3 | MIT
- rust:winreg==0.55.0 | MIT
- rust:wit-bindgen==0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wit-bindgen==0.57.1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wit-bindgen-core==0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wit-bindgen-rust==0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wit-bindgen-rust-macro==0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wit-component==0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:wit-parser==0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT
- rust:writeable==0.6.3 | Unicode-3.0
- rust:wry==0.55.1 | Apache-2.0 OR MIT
- rust:x11==2.21.0 | MIT
- rust:x11-dl==2.21.0 | MIT
- rust:yoke==0.8.3 | Unicode-3.0
- rust:yoke-derive==0.8.2 | Unicode-3.0
- rust:zbus==5.16.0 | MIT
- rust:zbus_macros==5.16.0 | MIT
- rust:zbus_names==4.3.2 | MIT
- rust:zerofrom==0.1.8 | Unicode-3.0
- rust:zerofrom-derive==0.1.7 | Unicode-3.0
- rust:zeroize==1.9.2 | Apache-2.0 OR MIT
- rust:zerotrie==0.2.4 | Unicode-3.0
- rust:zerovec==0.11.6 | Unicode-3.0
- rust:zerovec-derive==0.11.3 | Unicode-3.0
- rust:zmij==1.0.21 | MIT
- rust:zvariant==5.12.0 | MIT
- rust:zvariant_derive==5.12.0 | MIT
- rust:zvariant_utils==3.4.0 | MIT
<!-- END TOWNLIGHT RUST MANIFEST -->

Rust crate count: 512

| Crate | Version | License |
| --- | --- | --- |
| adler2 | 2.0.1 | 0BSD OR MIT OR Apache-2.0 |
| aho-corasick | 1.1.4 | Unlicense OR MIT |
| alloc-no-stdlib | 2.0.4 | BSD-3-Clause |
| alloc-stdlib | 0.2.2 | BSD-3-Clause |
| android_system_properties | 0.1.5 | MIT/Apache-2.0 |
| anyhow | 1.0.102 | MIT OR Apache-2.0 |
| argon2 | 0.5.3 | MIT OR Apache-2.0 |
| async-broadcast | 0.7.2 | MIT OR Apache-2.0 |
| async-channel | 2.5.0 | Apache-2.0 OR MIT |
| async-executor | 1.14.0 | Apache-2.0 OR MIT |
| async-io | 2.6.0 | Apache-2.0 OR MIT |
| async-lock | 3.4.2 | Apache-2.0 OR MIT |
| async-process | 2.5.0 | Apache-2.0 OR MIT |
| async-recursion | 1.1.1 | MIT OR Apache-2.0 |
| async-signal | 0.2.14 | Apache-2.0 OR MIT |
| async-task | 4.7.1 | Apache-2.0 OR MIT |
| async-trait | 0.1.89 | MIT OR Apache-2.0 |
| atk | 0.18.2 | MIT |
| atk-sys | 0.18.2 | MIT |
| atomic-waker | 1.1.2 | Apache-2.0 OR MIT |
| autocfg | 1.5.1 | Apache-2.0 OR MIT |
| base64 | 0.21.7 | MIT OR Apache-2.0 |
| base64 | 0.22.1 | MIT OR Apache-2.0 |
| base64ct | 1.8.3 | Apache-2.0 OR MIT |
| bit-set | 0.8.0 | Apache-2.0 OR MIT |
| bit-vec | 0.8.0 | Apache-2.0 OR MIT |
| bitflags | 1.3.2 | MIT/Apache-2.0 |
| bitflags | 2.13.0 | MIT OR Apache-2.0 |
| blake2 | 0.10.6 | MIT OR Apache-2.0 |
| block-buffer | 0.10.4 | MIT OR Apache-2.0 |
| block2 | 0.6.2 | MIT |
| blocking | 1.6.2 | Apache-2.0 OR MIT |
| brotli | 8.0.3 | BSD-3-Clause AND MIT |
| brotli-decompressor | 5.0.1 | BSD-3-Clause/MIT |
| bs58 | 0.5.1 | MIT/Apache-2.0 |
| bumpalo | 3.20.3 | MIT OR Apache-2.0 |
| bytemuck | 1.25.0 | Zlib OR Apache-2.0 OR MIT |
| byteorder | 1.5.0 | Unlicense OR MIT |
| bytes | 1.11.1 | MIT |
| cairo-rs | 0.18.5 | MIT |
| cairo-sys-rs | 0.18.2 | MIT |
| camino | 1.2.2 | MIT OR Apache-2.0 |
| cargo-platform | 0.1.9 | MIT OR Apache-2.0 |
| cargo_metadata | 0.19.2 | MIT |
| cargo_toml | 0.22.3 | Apache-2.0 OR MIT |
| cc | 1.2.64 | MIT OR Apache-2.0 |
| cesu8 | 1.1.0 | Apache-2.0/MIT |
| cfb | 0.7.3 | MIT |
| cfg-expr | 0.15.8 | MIT OR Apache-2.0 |
| cfg-if | 1.0.4 | MIT OR Apache-2.0 |
| chrono | 0.4.45 | MIT OR Apache-2.0 |
| combine | 4.6.7 | MIT |
| concurrent-queue | 2.5.0 | Apache-2.0 OR MIT |
| cookie | 0.18.1 | MIT OR Apache-2.0 |
| core-foundation | 0.10.1 | MIT OR Apache-2.0 |
| core-foundation-sys | 0.8.7 | MIT OR Apache-2.0 |
| core-graphics | 0.25.0 | MIT OR Apache-2.0 |
| core-graphics-types | 0.2.0 | MIT OR Apache-2.0 |
| cpufeatures | 0.2.17 | MIT OR Apache-2.0 |
| crc32fast | 1.5.0 | MIT OR Apache-2.0 |
| crossbeam-channel | 0.5.15 | MIT OR Apache-2.0 |
| crossbeam-utils | 0.8.21 | MIT OR Apache-2.0 |
| crypto-common | 0.1.7 | MIT OR Apache-2.0 |
| cssparser | 0.36.0 | MPL-2.0 |
| cssparser-macros | 0.6.1 | MPL-2.0 |
| ctor | 0.8.0 | Apache-2.0 OR MIT |
| ctor-proc-macro | 0.0.7 | Apache-2.0 OR MIT |
| darling | 0.23.0 | MIT |
| darling_core | 0.23.0 | MIT |
| darling_macro | 0.23.0 | MIT |
| dbus | 0.9.11 | Apache-2.0/MIT |
| deranged | 0.5.8 | MIT OR Apache-2.0 |
| derive_more | 2.1.1 | MIT |
| derive_more-impl | 2.1.1 | MIT |
| digest | 0.10.7 | MIT OR Apache-2.0 |
| dirs | 6.0.0 | MIT OR Apache-2.0 |
| dirs-sys | 0.5.0 | MIT OR Apache-2.0 |
| dispatch2 | 0.3.1 | Zlib OR Apache-2.0 OR MIT |
| displaydoc | 0.2.6 | MIT OR Apache-2.0 |
| dlib | 0.5.3 | MIT |
| dlopen2 | 0.8.2 | MIT |
| dlopen2_derive | 0.4.3 | MIT |
| dom_query | 0.27.0 | MIT |
| downcast-rs | 1.2.1 | MIT/Apache-2.0 |
| dpi | 0.1.2 | Apache-2.0 AND MIT |
| dtoa | 1.0.11 | MIT OR Apache-2.0 |
| dtoa-short | 0.3.5 | MPL-2.0 |
| dtor | 0.3.0 | Apache-2.0 OR MIT |
| dtor-proc-macro | 0.0.6 | Apache-2.0 OR MIT |
| dunce | 1.0.5 | CC0-1.0 OR MIT-0 OR Apache-2.0 |
| dyn-clone | 1.0.20 | MIT OR Apache-2.0 |
| embed-resource | 3.0.9 | MIT |
| embed_plist | 1.2.2 | MIT OR Apache-2.0 |
| endi | 1.1.1 | MIT |
| enumflags2 | 0.7.12 | MIT OR Apache-2.0 |
| enumflags2_derive | 0.7.12 | MIT OR Apache-2.0 |
| equivalent | 1.0.2 | Apache-2.0 OR MIT |
| erased-serde | 0.4.10 | MIT OR Apache-2.0 |
| errno | 0.3.14 | MIT OR Apache-2.0 |
| event-listener | 5.4.1 | Apache-2.0 OR MIT |
| event-listener-strategy | 0.5.4 | Apache-2.0 OR MIT |
| fastrand | 2.4.1 | Apache-2.0 OR MIT |
| fdeflate | 0.3.7 | MIT OR Apache-2.0 |
| field-offset | 0.3.6 | MIT OR Apache-2.0 |
| find-msvc-tools | 0.1.9 | MIT OR Apache-2.0 |
| flate2 | 1.1.9 | MIT OR Apache-2.0 |
| fnv | 1.0.7 | Apache-2.0 / MIT |
| foldhash | 0.1.5 | Zlib |
| foldhash | 0.2.0 | Zlib |
| foreign-types | 0.3.2 | MIT/Apache-2.0 |
| foreign-types | 0.5.0 | MIT/Apache-2.0 |
| foreign-types-macros | 0.2.3 | MIT/Apache-2.0 |
| foreign-types-shared | 0.1.1 | MIT/Apache-2.0 |
| foreign-types-shared | 0.3.1 | MIT/Apache-2.0 |
| form_urlencoded | 1.2.2 | MIT OR Apache-2.0 |
| futures-channel | 0.3.32 | MIT OR Apache-2.0 |
| futures-core | 0.3.32 | MIT OR Apache-2.0 |
| futures-executor | 0.3.32 | MIT OR Apache-2.0 |
| futures-io | 0.3.32 | MIT OR Apache-2.0 |
| futures-lite | 2.6.1 | Apache-2.0 OR MIT |
| futures-macro | 0.3.32 | MIT OR Apache-2.0 |
| futures-sink | 0.3.32 | MIT OR Apache-2.0 |
| futures-task | 0.3.32 | MIT OR Apache-2.0 |
| futures-util | 0.3.32 | MIT OR Apache-2.0 |
| gdk | 0.18.2 | MIT |
| gdk-pixbuf | 0.18.5 | MIT |
| gdk-pixbuf-sys | 0.18.0 | MIT |
| gdk-sys | 0.18.2 | MIT |
| gdkwayland-sys | 0.18.2 | MIT |
| gdkx11 | 0.18.2 | MIT |
| gdkx11-sys | 0.18.2 | MIT |
| generic-array | 0.14.7 | MIT |
| getrandom | 0.2.17 | MIT OR Apache-2.0 |
| getrandom | 0.3.4 | MIT OR Apache-2.0 |
| getrandom | 0.4.2 | MIT OR Apache-2.0 |
| gio | 0.18.4 | MIT |
| gio-sys | 0.18.1 | MIT |
| glib | 0.18.5 | MIT |
| glib-macros | 0.18.5 | MIT |
| glib-sys | 0.18.1 | MIT |
| glob | 0.3.3 | MIT OR Apache-2.0 |
| gobject-sys | 0.18.0 | MIT |
| gtk | 0.18.2 | MIT |
| gtk-sys | 0.18.2 | MIT |
| gtk3-macros | 0.18.2 | MIT |
| hashbrown | 0.12.3 | MIT OR Apache-2.0 |
| hashbrown | 0.15.5 | MIT OR Apache-2.0 |
| hashbrown | 0.17.1 | MIT OR Apache-2.0 |
| heck | 0.4.1 | MIT OR Apache-2.0 |
| heck | 0.5.0 | MIT OR Apache-2.0 |
| hermit-abi | 0.5.2 | MIT OR Apache-2.0 |
| hex | 0.4.3 | MIT OR Apache-2.0 |
| html5ever | 0.38.0 | MIT OR Apache-2.0 |
| http | 1.4.2 | MIT OR Apache-2.0 |
| http-body | 1.0.1 | MIT |
| http-body-util | 0.1.3 | MIT |
| httparse | 1.10.1 | MIT OR Apache-2.0 |
| hyper | 1.10.1 | MIT |
| hyper-tls | 0.6.0 | MIT/Apache-2.0 |
| hyper-util | 0.1.20 | MIT |
| iana-time-zone | 0.1.65 | MIT OR Apache-2.0 |
| iana-time-zone-haiku | 0.1.2 | MIT OR Apache-2.0 |
| ico | 0.5.0 | MIT |
| icu_collections | 2.2.0 | Unicode-3.0 |
| icu_locale_core | 2.2.0 | Unicode-3.0 |
| icu_normalizer | 2.2.0 | Unicode-3.0 |
| icu_normalizer_data | 2.2.0 | Unicode-3.0 |
| icu_properties | 2.2.0 | Unicode-3.0 |
| icu_properties_data | 2.2.0 | Unicode-3.0 |
| icu_provider | 2.2.0 | Unicode-3.0 |
| id-arena | 2.3.0 | MIT/Apache-2.0 |
| ident_case | 1.0.1 | MIT/Apache-2.0 |
| idna | 1.1.0 | MIT OR Apache-2.0 |
| idna_adapter | 1.2.2 | Apache-2.0 OR MIT |
| indexmap | 1.9.3 | Apache-2.0 OR MIT |
| indexmap | 2.14.0 | Apache-2.0 OR MIT |
| infer | 0.19.0 | MIT |
| ipnet | 2.12.0 | MIT OR Apache-2.0 |
| itoa | 1.0.18 | MIT OR Apache-2.0 |
| javascriptcore-rs | 1.1.2 | MIT |
| javascriptcore-rs-sys | 1.1.1 | MIT |
| jni | 0.21.1 | MIT/Apache-2.0 |
| jni-sys | 0.3.1 | MIT OR Apache-2.0 |
| jni-sys | 0.4.1 | MIT OR Apache-2.0 |
| jni-sys-macros | 0.4.1 | MIT OR Apache-2.0 |
| js-sys | 0.3.102 | MIT OR Apache-2.0 |
| json-patch | 3.0.1 | MIT/Apache-2.0 |
| jsonptr | 0.6.3 | MIT OR Apache-2.0 |
| keyboard-types | 0.7.0 | MIT OR Apache-2.0 |
| leb128fmt | 0.1.0 | MIT OR Apache-2.0 |
| libappindicator | 0.9.0 | Apache-2.0 OR MIT |
| libappindicator-sys | 0.9.0 | Apache-2.0 OR MIT |
| libc | 0.2.186 | MIT OR Apache-2.0 |
| libdbus-sys | 0.2.7 | Apache-2.0/MIT |
| libloading | 0.7.4 | ISC |
| libredox | 0.1.17 | MIT |
| linux-raw-sys | 0.12.1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| litemap | 0.8.2 | Unicode-3.0 |
| lock_api | 0.4.14 | MIT OR Apache-2.0 |
| log | 0.4.32 | MIT OR Apache-2.0 |
| markup5ever | 0.38.0 | MIT OR Apache-2.0 |
| memchr | 2.8.2 | Unlicense OR MIT |
| memoffset | 0.9.1 | MIT |
| mime | 0.3.17 | MIT OR Apache-2.0 |
| miniz_oxide | 0.8.9 | MIT OR Zlib OR Apache-2.0 |
| mio | 1.2.1 | MIT |
| muda | 0.19.2 | Apache-2.0 OR MIT |
| native-tls | 0.2.18 | MIT OR Apache-2.0 |
| ndk | 0.9.0 | MIT OR Apache-2.0 |
| ndk-sys | 0.6.0+11769913 | MIT OR Apache-2.0 |
| new_debug_unreachable | 1.0.6 | MIT |
| num-conv | 0.2.2 | MIT OR Apache-2.0 |
| num-traits | 0.2.19 | MIT OR Apache-2.0 |
| num_enum | 0.7.6 | BSD-3-Clause OR MIT OR Apache-2.0 |
| num_enum_derive | 0.7.6 | BSD-3-Clause OR MIT OR Apache-2.0 |
| objc2 | 0.6.4 | MIT |
| objc2-app-kit | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-cloud-kit | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-core-data | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-core-foundation | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-core-graphics | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-core-image | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-core-location | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-core-text | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-encode | 4.1.0 | MIT |
| objc2-exception-helper | 0.1.1 | Zlib OR Apache-2.0 OR MIT |
| objc2-foundation | 0.3.2 | MIT |
| objc2-io-surface | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-quartz-core | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-ui-kit | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-user-notifications | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| objc2-web-kit | 0.3.2 | Zlib OR Apache-2.0 OR MIT |
| once_cell | 1.21.4 | MIT OR Apache-2.0 |
| openssl | 0.10.82 | Apache-2.0 |
| openssl-macros | 0.1.1 | MIT/Apache-2.0 |
| openssl-probe | 0.2.2 | MIT OR Apache-2.0 |
| openssl-sys | 0.9.118 | MIT |
| option-ext | 0.2.0 | MPL-2.0 |
| ordered-stream | 0.2.0 | MIT OR Apache-2.0 |
| pango | 0.18.3 | MIT |
| pango-sys | 0.18.0 | MIT |
| parking | 2.2.1 | Apache-2.0 OR MIT |
| parking_lot | 0.12.5 | MIT OR Apache-2.0 |
| parking_lot_core | 0.9.12 | MIT OR Apache-2.0 |
| password-hash | 0.5.0 | MIT OR Apache-2.0 |
| percent-encoding | 2.3.2 | MIT OR Apache-2.0 |
| phf | 0.13.1 | MIT |
| phf_codegen | 0.13.1 | MIT |
| phf_generator | 0.13.1 | MIT |
| phf_macros | 0.13.1 | MIT |
| phf_shared | 0.13.1 | MIT |
| pin-project-lite | 0.2.17 | Apache-2.0 OR MIT |
| piper | 0.2.5 | MIT OR Apache-2.0 |
| pkg-config | 0.3.33 | MIT OR Apache-2.0 |
| plist | 1.9.0 | MIT |
| png | 0.17.16 | MIT OR Apache-2.0 |
| png | 0.18.1 | MIT OR Apache-2.0 |
| polling | 3.11.0 | Apache-2.0 OR MIT |
| pollster | 0.4.0 | Apache-2.0/MIT |
| potential_utf | 0.1.5 | Unicode-3.0 |
| powerfmt | 0.2.0 | MIT OR Apache-2.0 |
| precomputed-hash | 0.1.1 | MIT |
| prettyplease | 0.2.37 | MIT OR Apache-2.0 |
| proc-macro-crate | 1.3.1 | MIT OR Apache-2.0 |
| proc-macro-crate | 2.0.2 | MIT OR Apache-2.0 |
| proc-macro-crate | 3.5.0 | MIT OR Apache-2.0 |
| proc-macro-error | 1.0.4 | MIT OR Apache-2.0 |
| proc-macro-error-attr | 1.0.4 | MIT OR Apache-2.0 |
| proc-macro2 | 1.0.106 | MIT OR Apache-2.0 |
| quick-xml | 0.39.4 | MIT |
| quote | 1.0.45 | MIT OR Apache-2.0 |
| r-efi | 5.3.0 | MIT OR Apache-2.0 OR LGPL-2.1-or-later |
| r-efi | 6.0.0 | MIT OR Apache-2.0 OR LGPL-2.1-or-later |
| rand_core | 0.6.4 | MIT OR Apache-2.0 |
| raw-window-handle | 0.6.2 | MIT OR Apache-2.0 OR Zlib |
| redox_syscall | 0.5.18 | MIT |
| redox_users | 0.5.2 | MIT |
| ref-cast | 1.0.25 | MIT OR Apache-2.0 |
| ref-cast-impl | 1.0.25 | MIT OR Apache-2.0 |
| regex | 1.12.4 | MIT OR Apache-2.0 |
| regex-automata | 0.4.14 | MIT OR Apache-2.0 |
| regex-syntax | 0.8.11 | MIT OR Apache-2.0 |
| reqwest | 0.13.4 | MIT OR Apache-2.0 |
| rfd | 0.17.2 | MIT |
| rustc-hash | 2.1.2 | Apache-2.0 OR MIT |
| rustc_version | 0.4.1 | MIT OR Apache-2.0 |
| rustix | 1.1.4 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| rustls-pki-types | 1.16.0 | MIT OR Apache-2.0 |
| rustversion | 1.0.22 | MIT OR Apache-2.0 |
| same-file | 1.0.6 | Unlicense/MIT |
| schannel | 0.1.30 | MIT |
| schemars | 0.8.22 | MIT |
| schemars | 0.9.0 | MIT |
| schemars | 1.2.1 | MIT |
| schemars_derive | 0.8.22 | MIT |
| scoped-tls | 1.0.1 | MIT/Apache-2.0 |
| scopeguard | 1.2.0 | MIT OR Apache-2.0 |
| security-framework | 3.7.0 | MIT OR Apache-2.0 |
| security-framework-sys | 2.17.0 | MIT OR Apache-2.0 |
| selectors | 0.36.1 | MPL-2.0 |
| semver | 1.0.28 | MIT OR Apache-2.0 |
| serde | 1.0.228 | MIT OR Apache-2.0 |
| serde-untagged | 0.1.9 | MIT OR Apache-2.0 |
| serde_core | 1.0.228 | MIT OR Apache-2.0 |
| serde_derive | 1.0.228 | MIT OR Apache-2.0 |
| serde_derive_internals | 0.29.1 | MIT OR Apache-2.0 |
| serde_json | 1.0.150 | MIT OR Apache-2.0 |
| serde_repr | 0.1.20 | MIT OR Apache-2.0 |
| serde_spanned | 0.6.9 | MIT OR Apache-2.0 |
| serde_spanned | 1.1.1 | MIT OR Apache-2.0 |
| serde_with | 3.21.0 | MIT OR Apache-2.0 |
| serde_with_macros | 3.21.0 | MIT OR Apache-2.0 |
| serialize-to-javascript | 0.1.2 | MIT OR Apache-2.0 |
| serialize-to-javascript-impl | 0.1.2 | MIT OR Apache-2.0 |
| servo_arc | 0.4.3 | MIT OR Apache-2.0 |
| sha2 | 0.10.9 | MIT OR Apache-2.0 |
| shlex | 2.0.1 | MIT OR Apache-2.0 |
| signal-hook-registry | 1.4.8 | MIT OR Apache-2.0 |
| simd-adler32 | 0.3.9 | MIT |
| siphasher | 1.0.3 | MIT/Apache-2.0 |
| slab | 0.4.12 | MIT |
| smallvec | 1.15.2 | MIT OR Apache-2.0 |
| socket2 | 0.6.4 | MIT OR Apache-2.0 |
| softbuffer | 0.4.8 | MIT OR Apache-2.0 |
| soup3 | 0.5.0 | MIT |
| soup3-sys | 0.5.0 | MIT |
| stable_deref_trait | 1.2.1 | MIT OR Apache-2.0 |
| string_cache | 0.9.0 | MIT OR Apache-2.0 |
| string_cache_codegen | 0.6.1 | MIT OR Apache-2.0 |
| strsim | 0.11.1 | MIT |
| subtle | 2.6.1 | BSD-3-Clause |
| swift-rs | 1.0.7 | MIT OR Apache-2.0 |
| syn | 1.0.109 | MIT OR Apache-2.0 |
| syn | 2.0.117 | MIT OR Apache-2.0 |
| sync_wrapper | 1.0.2 | Apache-2.0 |
| synstructure | 0.13.2 | MIT |
| system-deps | 6.2.2 | MIT OR Apache-2.0 |
| tao | 0.35.3 | Apache-2.0 |
| tao-macros | 0.1.3 | MIT OR Apache-2.0 |
| target-lexicon | 0.12.16 | Apache-2.0 WITH LLVM-exception |
| tauri | 2.11.2 | Apache-2.0 OR MIT |
| tauri-build | 2.6.2 | Apache-2.0 OR MIT |
| tauri-codegen | 2.6.2 | Apache-2.0 OR MIT |
| tauri-macros | 2.6.2 | Apache-2.0 OR MIT |
| tauri-plugin-single-instance | 2.4.2 | Apache-2.0 OR MIT |
| tauri-runtime | 2.11.2 | Apache-2.0 OR MIT |
| tauri-runtime-wry | 2.11.2 | Apache-2.0 OR MIT |
| tauri-utils | 2.9.2 | Apache-2.0 OR MIT |
| tauri-winres | 0.3.6 | MIT |
| tempfile | 3.27.0 | MIT OR Apache-2.0 |
| tendril | 0.5.0 | MIT OR Apache-2.0 |
| thiserror | 1.0.69 | MIT OR Apache-2.0 |
| thiserror | 2.0.18 | MIT OR Apache-2.0 |
| thiserror-impl | 1.0.69 | MIT OR Apache-2.0 |
| thiserror-impl | 2.0.18 | MIT OR Apache-2.0 |
| time | 0.3.47 | MIT OR Apache-2.0 |
| time-core | 0.1.8 | MIT OR Apache-2.0 |
| time-macros | 0.2.27 | MIT OR Apache-2.0 |
| tinystr | 0.8.3 | Unicode-3.0 |
| tinyvec | 1.11.0 | Zlib OR Apache-2.0 OR MIT |
| tinyvec_macros | 0.1.1 | MIT OR Apache-2.0 OR Zlib |
| tokio | 1.52.3 | MIT |
| tokio-native-tls | 0.3.1 | MIT |
| tokio-util | 0.7.18 | MIT |
| toml | 0.8.2 | MIT OR Apache-2.0 |
| toml | 0.9.12+spec-1.1.0 | MIT OR Apache-2.0 |
| toml | 1.1.2+spec-1.1.0 | MIT OR Apache-2.0 |
| toml_datetime | 0.6.3 | MIT OR Apache-2.0 |
| toml_datetime | 0.7.5+spec-1.1.0 | MIT OR Apache-2.0 |
| toml_datetime | 1.1.1+spec-1.1.0 | MIT OR Apache-2.0 |
| toml_edit | 0.19.15 | MIT OR Apache-2.0 |
| toml_edit | 0.20.2 | MIT OR Apache-2.0 |
| toml_edit | 0.25.12+spec-1.1.0 | MIT OR Apache-2.0 |
| toml_parser | 1.1.2+spec-1.1.0 | MIT OR Apache-2.0 |
| toml_writer | 1.1.1+spec-1.1.0 | MIT OR Apache-2.0 |
| tower | 0.5.3 | MIT |
| tower-http | 0.6.11 | MIT |
| tower-layer | 0.3.3 | MIT |
| tower-service | 0.3.3 | MIT |
| tracing | 0.1.44 | MIT |
| tracing-attributes | 0.1.31 | MIT |
| tracing-core | 0.1.36 | MIT |
| tray-icon | 0.23.1 | MIT OR Apache-2.0 |
| try-lock | 0.2.5 | MIT |
| typeid | 1.0.3 | MIT OR Apache-2.0 |
| typenum | 1.20.1 | MIT OR Apache-2.0 |
| uds_windows | 1.2.1 | MIT |
| unic-char-property | 0.9.0 | MIT/Apache-2.0 |
| unic-char-range | 0.9.0 | MIT/Apache-2.0 |
| unic-common | 0.9.0 | MIT/Apache-2.0 |
| unic-ucd-ident | 0.9.0 | MIT/Apache-2.0 |
| unic-ucd-version | 0.9.0 | MIT/Apache-2.0 |
| unicode-ident | 1.0.24 | (MIT OR Apache-2.0) AND Unicode-3.0 |
| unicode-segmentation | 1.13.3 | MIT OR Apache-2.0 |
| unicode-xid | 0.2.6 | MIT OR Apache-2.0 |
| url | 2.5.8 | MIT OR Apache-2.0 |
| urlpattern | 0.3.0 | MIT |
| utf-8 | 0.7.6 | MIT OR Apache-2.0 |
| utf8_iter | 1.0.4 | Apache-2.0 OR MIT |
| uuid | 1.23.3 | Apache-2.0 OR MIT |
| vcpkg | 0.2.15 | MIT/Apache-2.0 |
| version-compare | 0.2.1 | MIT |
| version_check | 0.9.5 | MIT/Apache-2.0 |
| vswhom | 0.1.0 | MIT |
| vswhom-sys | 0.1.3 | MIT |
| walkdir | 2.5.0 | Unlicense/MIT |
| want | 0.3.1 | MIT |
| wasi | 0.11.1+wasi-snapshot-preview1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wasip2 | 1.0.4+wasi-0.2.12 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wasip3 | 0.4.0+wasi-0.3.0-rc-2026-01-06 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wasm-bindgen | 0.2.125 | MIT OR Apache-2.0 |
| wasm-bindgen-futures | 0.4.75 | MIT OR Apache-2.0 |
| wasm-bindgen-macro | 0.2.125 | MIT OR Apache-2.0 |
| wasm-bindgen-macro-support | 0.2.125 | MIT OR Apache-2.0 |
| wasm-bindgen-shared | 0.2.125 | MIT OR Apache-2.0 |
| wasm-encoder | 0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wasm-metadata | 0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wasm-streams | 0.5.0 | MIT OR Apache-2.0 |
| wasmparser | 0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wayland-backend | 0.3.15 | MIT |
| wayland-client | 0.31.14 | MIT |
| wayland-protocols | 0.32.12 | MIT |
| wayland-scanner | 0.31.10 | MIT |
| wayland-sys | 0.31.11 | MIT |
| web-sys | 0.3.102 | MIT OR Apache-2.0 |
| web_atoms | 0.2.4 | MIT OR Apache-2.0 |
| webkit2gtk | 2.0.2 | MIT |
| webkit2gtk-sys | 2.0.2 | MIT |
| webview2-com | 0.38.2 | MIT |
| webview2-com-macros | 0.8.1 | MIT |
| webview2-com-sys | 0.38.2 | MIT |
| winapi | 0.3.9 | MIT/Apache-2.0 |
| winapi-i686-pc-windows-gnu | 0.4.0 | MIT/Apache-2.0 |
| winapi-util | 0.1.11 | Unlicense OR MIT |
| winapi-x86_64-pc-windows-gnu | 0.4.0 | MIT/Apache-2.0 |
| window-vibrancy | 0.6.0 | Apache-2.0 OR MIT |
| windows | 0.61.3 | MIT OR Apache-2.0 |
| windows-collections | 0.2.0 | MIT OR Apache-2.0 |
| windows-core | 0.61.2 | MIT OR Apache-2.0 |
| windows-core | 0.62.2 | MIT OR Apache-2.0 |
| windows-future | 0.2.1 | MIT OR Apache-2.0 |
| windows-implement | 0.60.2 | MIT OR Apache-2.0 |
| windows-interface | 0.59.3 | MIT OR Apache-2.0 |
| windows-link | 0.1.3 | MIT OR Apache-2.0 |
| windows-link | 0.2.1 | MIT OR Apache-2.0 |
| windows-numerics | 0.2.0 | MIT OR Apache-2.0 |
| windows-result | 0.3.4 | MIT OR Apache-2.0 |
| windows-result | 0.4.1 | MIT OR Apache-2.0 |
| windows-strings | 0.4.2 | MIT OR Apache-2.0 |
| windows-strings | 0.5.1 | MIT OR Apache-2.0 |
| windows-sys | 0.45.0 | MIT OR Apache-2.0 |
| windows-sys | 0.59.0 | MIT OR Apache-2.0 |
| windows-sys | 0.60.2 | MIT OR Apache-2.0 |
| windows-sys | 0.61.2 | MIT OR Apache-2.0 |
| windows-targets | 0.42.2 | MIT OR Apache-2.0 |
| windows-targets | 0.52.6 | MIT OR Apache-2.0 |
| windows-targets | 0.53.5 | MIT OR Apache-2.0 |
| windows-threading | 0.1.0 | MIT OR Apache-2.0 |
| windows-version | 0.1.7 | MIT OR Apache-2.0 |
| windows_aarch64_gnullvm | 0.42.2 | MIT OR Apache-2.0 |
| windows_aarch64_gnullvm | 0.52.6 | MIT OR Apache-2.0 |
| windows_aarch64_gnullvm | 0.53.1 | MIT OR Apache-2.0 |
| windows_aarch64_msvc | 0.42.2 | MIT OR Apache-2.0 |
| windows_aarch64_msvc | 0.52.6 | MIT OR Apache-2.0 |
| windows_aarch64_msvc | 0.53.1 | MIT OR Apache-2.0 |
| windows_i686_gnu | 0.42.2 | MIT OR Apache-2.0 |
| windows_i686_gnu | 0.52.6 | MIT OR Apache-2.0 |
| windows_i686_gnu | 0.53.1 | MIT OR Apache-2.0 |
| windows_i686_gnullvm | 0.52.6 | MIT OR Apache-2.0 |
| windows_i686_gnullvm | 0.53.1 | MIT OR Apache-2.0 |
| windows_i686_msvc | 0.42.2 | MIT OR Apache-2.0 |
| windows_i686_msvc | 0.52.6 | MIT OR Apache-2.0 |
| windows_i686_msvc | 0.53.1 | MIT OR Apache-2.0 |
| windows_x86_64_gnu | 0.42.2 | MIT OR Apache-2.0 |
| windows_x86_64_gnu | 0.52.6 | MIT OR Apache-2.0 |
| windows_x86_64_gnu | 0.53.1 | MIT OR Apache-2.0 |
| windows_x86_64_gnullvm | 0.42.2 | MIT OR Apache-2.0 |
| windows_x86_64_gnullvm | 0.52.6 | MIT OR Apache-2.0 |
| windows_x86_64_gnullvm | 0.53.1 | MIT OR Apache-2.0 |
| windows_x86_64_msvc | 0.42.2 | MIT OR Apache-2.0 |
| windows_x86_64_msvc | 0.52.6 | MIT OR Apache-2.0 |
| windows_x86_64_msvc | 0.53.1 | MIT OR Apache-2.0 |
| winnow | 0.5.40 | MIT |
| winnow | 0.7.15 | MIT |
| winnow | 1.0.3 | MIT |
| winreg | 0.55.0 | MIT |
| wit-bindgen | 0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wit-bindgen | 0.57.1 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wit-bindgen-core | 0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wit-bindgen-rust | 0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wit-bindgen-rust-macro | 0.51.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wit-component | 0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| wit-parser | 0.244.0 | Apache-2.0 WITH LLVM-exception OR Apache-2.0 OR MIT |
| writeable | 0.6.3 | Unicode-3.0 |
| wry | 0.55.1 | Apache-2.0 OR MIT |
| x11 | 2.21.0 | MIT |
| x11-dl | 2.21.0 | MIT |
| yoke | 0.8.3 | Unicode-3.0 |
| yoke-derive | 0.8.2 | Unicode-3.0 |
| zbus | 5.16.0 | MIT |
| zbus_macros | 5.16.0 | MIT |
| zbus_names | 4.3.2 | MIT |
| zerofrom | 0.1.8 | Unicode-3.0 |
| zerofrom-derive | 0.1.7 | Unicode-3.0 |
| zeroize | 1.9.2 | Apache-2.0 OR MIT |
| zerotrie | 0.2.4 | Unicode-3.0 |
| zerovec | 0.11.6 | Unicode-3.0 |
| zerovec-derive | 0.11.3 | Unicode-3.0 |
| zmij | 1.0.21 | MIT |
| zvariant | 5.12.0 | MIT |
| zvariant_derive | 5.12.0 | MIT |
| zvariant_utils | 3.4.0 | MIT |

## GPL and AGPL components

One shipped component is under the GNU General Public License:

- **PostGIS 3.6.2** - GPL-2.0-or-later. It ships as a separate PostgreSQL extension and
  is not linked into Townlight code. The source offer below covers it.

No other third-party component in the payload, the npm lock, or the Rust lock is under
GPL or AGPL. LGPL components (FFmpeg, GStreamer, psycopg2-binary, glib, cairo, pango,
libsoup and the rest of the GStreamer dependency set) are used as separate libraries.
Two Rust crates (`r-efi`) offer LGPL-2.1-or-later as one of three choices; Townlight uses
them under MIT or Apache-2.0.

### Source offer for PostGIS

The release `postgis-bundle-pg17-3.6.2` in <https://github.com/townlight/third-party>
holds an unmodified copy of the PostGIS 3.6.2 Windows bundle for PostgreSQL 17 and the
upstream source code for PostGIS 3.6.2, GEOS 3.14.1 and pgRouting 4.0.1. The release also
carries this written offer in `SOURCE-OFFER.md`:

<https://github.com/townlight/third-party/blob/main/SOURCE-OFFER.md>

This is the offer that applies to the PostGIS add-on shipped in this product. For at
least three years from 2026-11-29, Townlight will give anyone a copy of the
complete corresponding source code for any GPL or LGPL component of that bundle that
Townlight is able to obtain, for no more than the cost of sending it. To ask, open an
issue at <https://github.com/townlight/third-party/issues>.

The bundle's own `bin/COPYING` (GPL-2.0) ships in the payload at `postgres/bin/COPYING`.

### First-party code

Townlight first-party packages are not third-party components and are not listed in the
manifests above. The repository LICENSE is Apache-2.0 for code and CC BY 4.0 for
documents. Note: the wheels in this build still declare `AGPL-3.0-only` in their package
metadata. That is a build-staleness issue in the first-party wheels, not a third-party
notice, and it is reported to the coordinator rather than changed here.

### TranslateGemma

TranslateGemma is under the Gemma Terms of Use (<https://ai.google.dev/gemma/terms>).
It is not present in this payload. Whether to keep it is an open decision for Scott; it is
listed here so the decision is visible and nothing is changed.

### License texts in the payload

The payload carries the license texts it can: `python/LICENSE.txt` (CPython),
`postgres/server_license.txt` and `postgres/bin/COPYING`,
`station/bin/FFMPEG-LICENSE.txt`, `station/licenses/ffmpeg/LICENSE.txt`,
`station/media-runtime/LICENSE.txt`, `station/media-runtime/LICENSE-BOM.md`,
`station/media-runtime/runtime-licenses/`,
`station/media-runtime/THIRD-PARTY-LICENSES/`,
`station/media-runtime/OCR/LICENSES/`, and
`station/media-runtime/dependencies/gstreamer/licenses/`. Python distributions carry
their own `LICENSE` files inside each `.dist-info` directory.


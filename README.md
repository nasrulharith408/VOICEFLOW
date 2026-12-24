# VoiceFlow

A user-centred, bilingual (English / Bahasa Melayu) IVR prototype with a phone simulator,
a traditional IVR for comparison, and an administrator side.
Final Year Project, Universiti Pertahanan Nasional Malaysia.

All accounts, bills, tickets and appointments shown are **demonstration data**.
No real telephone line or payment is involved.

## Run it

You need [Python 3.10+](https://www.python.org/downloads/) (tick **Add to PATH**) and
**Google Chrome or Microsoft Edge**.

| System | Do this |
|---|---|
| Windows | Double-click `run.bat` |
| macOS / Linux | `./run.sh` |

The first start installs Flask (needs internet). The browser then opens
<http://127.0.0.1:5000/ivr>. Set the `PORT` environment variable to use another port.

## Install from GitHub

### Windows

Open **Command Prompt** or **PowerShell**, then run:

```powershell
git clone https://github.com/nasrulharith408/VOICEFLOW.git
cd VOICEFLOW
py -3 -m venv venv
venv\Scripts\activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

For subsequent starts, open a terminal in the project folder and run:

```powershell
venv\Scripts\activate
python run.py
```

You can also simply double-click `run.bat`; it creates the virtual environment and installs
the requirements automatically.

### macOS or Linux

Open a terminal, then run:

```bash
git clone https://github.com/nasrulharith408/VOICEFLOW.git
cd VOICEFLOW
python3 -m venv venv
source venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run.py
```

For subsequent starts:

```bash
source venv/bin/activate
python run.py
```

You can also run `./run.sh` after making it executable with `chmod +x run.sh`.

After startup, open <http://127.0.0.1:5000/ivr>. To stop the server, press `Ctrl+C`.

**Voice:** allow the microphone when asked. Chrome and Edge send speech to their
online recognition service, so voice needs an internet connection. Keypad and typing work offline.
Malay voice quality depends on the voices installed; Edge usually offers natural Malay voices.

**Admin:** <http://127.0.0.1:5000/login> with `admin` / `admin123`.
This is a demo password; change it under Admin → Settings.

## Five-minute test for the examiner

1. **Simulator** – press Call, say "English", then "patient".
2. Say "I want to pay my bill", then "yes".
3. Say "main menu", then "my internet is broken".
4. End the call and rate it. Press Call again, choose BM, say "saya nak buat janji temu".
5. Call again and say two meaningless things: the call goes to an agent and offers a callback.
6. **Agent handover** – log in as admin in a second window, open *Agent desk*, then press 0 in the simulator. Accept, reply, resolve.
7. **Evaluation** – enter a participant code, run one task on each system, submit the SUS form, then see Admin → Evaluation.

## How it follows the thesis

| Thesis item | In the prototype |
|---|---|
| FR1 language selection | First question of every call |
| FR2 natural language | Speech, typing; several recognition alternatives are checked |
| FR3 max 3–4 options | At every level, including the agent option (`#` = back is a navigation key) |
| FR4 personalisation | Menu depends on citizen, customer, patient or business |
| FR5 agent at every level | Key 0 or say "agent" / "petugas" |
| FR6 callback | Offered when the estimated wait is over 3 minutes |
| NFR2 response under 2 s | Response time shown in simulator and dashboard |
| NFR3 clear, slow prompts | Speaking speed control (default 0.9), `*` repeats |
| Fig. 4.6 hierarchy | Billing (pay / balance), Support (technical / account), Agent; Appointments added for patient, citizen and business |
| Fig. 4.7 two failed attempts | Automatic transfer to an agent |
| Phase 5 evaluation | Task time, errors, success and SUS for both systems, CSV export |

## Limits (for the report)

- A simulator, not a telephone system (see thesis 4.1.1.3).
- Understanding is rule-based: phrases outside its vocabulary are not understood.
  New words can be added under Admin → Voice keywords.
- Recognition accuracy depends on the browser, microphone, accent and noise.
- The traditional IVR is a scripted representative baseline, not any organisation's real menu.
- Designed to run on one computer. Do not put it on the public internet as it is.

## Data and tests

Data is stored in `voiceflow_v2.db` under `%LOCALAPPDATA%\VoiceFlow`
(`~/VoiceFlow` on macOS/Linux), outside the project folder.

```text
python -m unittest discover -s tests
```

## Optional Windows .exe

```text
python -m pip install -r requirements-desktop.txt
pyinstaller --clean --noconfirm VOICEFLOW.spec
```

Speech recognition often does **not** work inside the desktop window (WebView).
For testing voice, use `run.bat` with Chrome or Edge.

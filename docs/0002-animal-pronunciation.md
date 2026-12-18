# Animal pronunciation practice

## Why

ông ngoại says *con voi* (elephant). The family sometimes hears “con zoi” when the child repeats it.
A pre-reader needs a clue she can use on her own.

## What

Try one elephant card in a separate game on localhost. Use ông ngoại’s recording as the family model.

| The child can | What she hears or sees |
| --- | --- |
| Tap the speaker | ông ngoại says *con voi*. A second button plays *voi* alone. |
| Try the first sound | A mouth picture shows the upper teeth touching the lower lip for *v*. |
| Record and replay | Two lines show how each voice rises and falls around its own middle pitch. |
| Try the ending again | An arrow shows a clear rise or fall when ông ngoại’s ending stays near level. |

## How

Use the recording for listening practice. Keep machine transcription in the parent panel.

| Research | Design choice |
| --- | --- |
| VietSpeech uses picture cards and family activities with Vietnamese-speaking children. [Family materials](https://www.csu.edu.au/research/vietspeech/info) | Pair the elephant picture with a familiar voice. |
| Researchers describe both Northern /v/ and Southern /j/ for *voi*. Both have the *ngang* tone. [Preschool speech study, p. 6](https://researchoutput.csu.edu.au/ws/portalfiles/portal/204519641/96932863_Accepted_manuscript.pdf#page=6) | Use the family’s chosen first sound. A pitch trace cannot identify /v/ or /z/. |
| A Vietnamese pronunciation research model compares speech with the expected sounds. [Interspeech paper](https://www.isca-archive.org/interspeech_2024/nguyen24b_interspeech.html) | Test any future first-sound detector against family judgments before it gives a child feedback. |
| Desktop Chrome lists a Vietnamese on-device speech pack. Availability depends on the browser and installed pack. [Web Speech proposal](https://github.com/WebAudio/web-speech-api/blob/main/explainers/on-device-speech-recognition.md#supported-languages) | Use a bundled model for repeatable offline tests on this Mac. |

- Capture sound in the browser. Keep the latest attempt in page memory.
- Compare the last 300 milliseconds of the pitch trace when enough readings exist. This gives a direction cue.
- Download the model once. Run PhoWhisper Tiny in a browser worker with WebAssembly. Serve all files from localhost. [Browser model](https://huggingface.co/huuquyet/PhoWhisper-tiny)

## Prototype tests

PhoWhisper Tiny recognized ông ngoại’s recording. Neither model identified the intended words of the synthetic pair.

| Input | Whisper Tiny | PhoWhisper Tiny |
| --- | --- | --- |
| [ông ngoại’s recording](../assets/anki/voice/1733736382285.m4a) | Con, con, con. | con voi. |
| Synthetic *con voi*, with /v/ | Vào tên. | tôi vô. |
| Synthetic “con zoi,” with /z/ | Thôi | tôi. |

We used one eSpeak Vietnamese voice for both synthetic clips. Only the initial consonant of the second syllable changed.
Both models ran in Chromium with external requests blocked. Each received audio and the Vietnamese language setting.

**Family trial**

- Let her watch one demonstration. Observe whether she can listen, record, find the clue, and retry unaided.
- Have a family member label each attempt by ear before opening the transcript. Allow an “unsure” answer.
- For a future detector, count accepted attempts it flags. Count /z/ attempts it misses. Include quiet speech and room noise.
- Keep first-sound feedback manual until family recordings show which differences a detector can hear.

<details>
<summary>Run the local prototype</summary>

Run from the repository root. Open `/prononciation.html` on the local server.

```sh
python3 scripts/build.py --standalone --practice
python3 scripts/prepare_whisper.py
python3 -m http.server 8137 --bind 127.0.0.1 --directory dist
```

</details>

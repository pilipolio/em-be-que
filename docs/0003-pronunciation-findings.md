# Pronunciation practice findings

A child can replay ông ngoại’s voice on all four cards. Automatic feedback still needs a family listening test.

| Question | What we tried or learned | Effect on the game |
| --- | --- | --- |
| What can a pre-reader copy? | VietSpeech pairs pictures with family practice. Vietnamese speakers can use different first sounds for *voi*. [Family activities](https://www.csu.edu.au/research/vietspeech/info) · [Preschool speech study](https://researchoutput.csu.edu.au/ws/portalfiles/portal/204519641/96932863_Accepted_manuscript.pdf#page=6) | Use the family recording. Give *v* a mouth picture. |
| Can a transcript identify “zoi”? | Whisper Tiny heard “Con, con, con” on the elephant recording. PhoWhisper Tiny heard “con voi.” Both missed the intended words on synthetic /v/ and /z/ examples. [Test inputs and outputs](0002-animal-pronunciation.md#prototype-tests) | Keep transcription in the parent panel. |
| Does the pitch line cover the animal name? | On *con thỏ*, the tracker found 18 pitch readings in *con* and zero in *thỏ*. The chart stretched *con* across the full width. [Recording](../assets/anki/voice/1739959104671.m4a) · [Pitch tracker](../src/practice-audio.js) | A full-width curve can hide a missing syllable. |
| Would a looser threshold help? | Raising the pitch detector’s acceptance threshold from 0.15 to 0.30 recovered eight scattered readings in *thỏ*. | Check those readings against the audio before drawing a line through them. |

## Tools we ran

Both recognizers processed the same three clips locally, with Vietnamese selected and external requests blocked.

| Tool or model | Use in the experiment |
| --- | --- |
| [Whisper Tiny](https://huggingface.co/Xenova/whisper-tiny) and [PhoWhisper Tiny](https://huggingface.co/huuquyet/PhoWhisper-tiny) | Compared quantized ONNX models on one family clip and two synthetic clips. PhoWhisper recognized the family clip. |
| [Transformers.js 2.17.2](https://www.npmjs.com/package/@xenova/transformers/v/2.17.2) | Ran each model in a browser worker with one WebAssembly thread. The [setup script](../scripts/prepare_whisper.py) pins the selected files. |
| [eSpeak NG](https://github.com/echogarden-project/espeak-ng-emscripten) | Synthesized *con voi* and *con doi* with one Vietnamese voice. Its phoneme output confirmed /v/ and /z/. |
| Web Audio and a [YIN-based tracker](https://pubmed.ncbi.nlm.nih.gov/12002874/) | Captured microphone audio with an AudioWorklet. Estimated pitch every 15 milliseconds at a sample rate of 16 kHz. |
| Playwright and Chromium | Tested the four cards with a simulated microphone. Checked replay, syllable playback, and distinct reference curves. |

## Tools we researched

These options have published evidence or examples. Their performance on the family recordings remains untested.

| Option | Why we looked at it |
| --- | --- |
| [Chrome on-device speech](https://github.com/WebAudio/web-speech-api/blob/main/explainers/on-device-speech-recognition.md#supported-languages) | Lists a Vietnamese speech pack. The API returns text and confidence. It offers no score for a particular consonant. |
| [sherpa-onnx Vietnamese Zipformer](https://k2-fsa.github.io/sherpa/onnx/pretrained_models/offline-transducer/zipformer-transducer-models.html#sherpa-onnx-zipformer-vi-30m-int8-2026-02-09-vietnamese) | Has a compact offline Vietnamese recognizer. The project also provides [browser runtime examples](https://k2-fsa.github.io/sherpa/onnx/wasm/index.html). |
| [LingWav2Vec2](https://www.isca-archive.org/interspeech_2024/nguyen24b_interspeech.html) | Compares Vietnamese speech with the expected sounds. Its challenge results concern pronunciation detection. Our card still needs child recordings. |
| [Praat filtered autocorrelation](https://praat.org/manual/pitch_analysis_by_filtered_autocorrelation.html) | Gives an independent pitch estimate for checking the rabbit recording. |

Pitch shows only one part of Vietnamese tone. The importance of voice quality varies by dialect. [Vietnamese tone perception study](https://www.sciencedirect.com/science/article/abs/pii/S0095447008000454)

**Next trial.** Check the rabbit reference with a second pitch tracker. Play *thỏ* alone with a dot that follows its pitch. Then see whether the child can hear and copy the turn. [Praat pitch methods](https://praat.org/manual/how_to_choose_a_pitch_analysis_method.html)

We tested listening, recording and replay in Chromium with a simulated microphone. Evidence from the child’s own voice is still missing.

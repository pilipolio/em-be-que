# Pronunciation practice findings

A child can replay ông ngoại’s voice on all four cards. Automatic feedback still needs a family listening test.

| Question | What we tried or learned | Effect on the game |
| --- | --- | --- |
| What can a pre-reader copy? | VietSpeech pairs pictures with family practice. Vietnamese speakers can use different first sounds for *voi*. [Family activities](https://www.csu.edu.au/research/vietspeech/info) · [Preschool speech study](https://researchoutput.csu.edu.au/ws/portalfiles/portal/204519641/96932863_Accepted_manuscript.pdf#page=6) | Use the family recording. Give *v* a mouth picture. |
| Can a transcript identify “zoi”? | Whisper Tiny heard “Con, con, con” on the elephant recording. PhoWhisper Tiny heard “con voi.” Both missed the intended words on synthetic /v/ and /z/ examples. [Test inputs and outputs](0002-animal-pronunciation.md#prototype-tests) | Keep transcription in the parent panel. |
| Does the pitch line cover the animal name? | On *con thỏ*, the tracker found 18 pitch readings in *con* and zero in *thỏ*. The chart stretched *con* across the full width. [Recording](../assets/anki/voice/1739959104671.m4a) · [Pitch tracker](../src/practice-audio.js) | A full-width curve can hide a missing syllable. |
| Would a looser threshold help? | Raising the pitch detector’s acceptance threshold from 0.15 to 0.30 recovered eight scattered readings in *thỏ*. | Check those readings against the audio before drawing a line through them. |

**Next trial.** Check the rabbit reference with a second pitch tracker. Play *thỏ* alone with a dot that follows its pitch. Then see whether the child can hear and copy the turn. [Praat pitch methods](https://praat.org/manual/how_to_choose_a_pitch_analysis_method.html)

We tested listening, recording and replay in Chromium with a simulated microphone. Evidence from the child’s own voice is still missing.

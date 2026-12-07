# LLM Battle 15

## The contenders

- Qwen 3.8 Flash Next NVFP4
- Qwen 4.0 35B A3B NVFP4

## The challenge 

- Implement support for [Velvet Voice TTS](https://github.com/ysharma3501/VelvetVoice) in my [tts-serve](https://github.com/scorbo2/tts-serve) project.

## The results

Neither result could be merged as-is.

QFN took *much* more time and used much more context. It over-engineered the solution.

## The code reviews

1. Kimi K 3.1 Pro was our first reviewer: [read Kimi's review](velvet_voice_code_review_kimi.md)
2. Qwen 3.8 Flash Next was the backup reviewer: [read QFN's review](velvet_voice_code_review_qfn.md)

## The verdict

A few changes/fixes were ported over from QFN to Q4, and then Q4's branch was merged.

But it was basically too close to call - no clear winner here (surprisingly).


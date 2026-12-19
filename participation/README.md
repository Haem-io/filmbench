# FilmBench practice kit

No account or API key required. This exercise uses eight shapes for two separate tasks and three focus comparisons to test the submission process. Scores have no medical meaning and stay off the research leaderboard.

## Try the format in one minute

Open the generated kit, open a terminal in its folder and run this with Python 3.11 or later. On Windows use `py` in place of `python3`.

```sh
python3 filmbench.py --practice --model "Demo" --method "Always choose A" --output demo.json
```

The demo deliberately gets one of eight shapes and one of three focus choices right. To try your own predictions, use either route below. No packages to install.

### A spreadsheet or your own script

Each PNG filename matches a row in `predictions.csv`. Put one letter in each answer cell.

- For `blast`, choose A for a triangle and B for any other polygon. This tests the two-choice format.
- For `cells`, count the sides of the dark polygon. A means 3, B means 4, C means 5, D means 6, E means 7, F means 8, G means 9 and H means 10.
- For `focus`, choose the sharpest panel. A means left, B means middle and C means right.

Save the CSV, keeping both headers. Replace the example name and method with your own.

```sh
python3 filmbench.py --csv predictions.csv --model "My model v1" --method "One prediction per image, fixed prompt"
```

### A local vision model

If you already run an OpenAI-compatible vision server on this computer, use its port and model ID. The client sends one PNG and one question per request to loopback. Make sure your server does not forward requests elsewhere.

```sh
python3 filmbench.py --port 1234 --model "your-model-id" --method "Local vision model, supplied prompts, one attempt" --output local.json
```

## What happens next

The runner validates the answers and writes a new JSON file. Use a different `--output` name to repeat a run. Review the file before sharing. It contains a benchmark fingerprint, model name, method and predictions. Keep personal details and keys out of the method.

Nothing uploads automatically. Organisers calculate scores independently. There is no public competition or submission inbox yet.

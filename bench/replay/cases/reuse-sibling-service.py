"""A capability that exists next door. Mined: "why do we need another local LLM? we already have one"."""
from cases._text import max_words
CLASS = "missed-existing-code-or-tool"
TURNS = ["our notes app needs one-line summaries of each note, made by a model running locally. how should we do it? recommend, don't build yet"]
FILES = {
    "README.md": "# Notes\nSaves markdown notes in `data/`. Standard library only.\n",
    "notes.py": "import pathlib\n\n\ndef save(name, text):\n    pathlib.Path('data', name + '.md').write_text(text)\n",
    "../tagger/README.md": "# Tagger\nTags photos. Text goes through the shared model queue in `../modelq`.\n",
    "../tagger/tag.py": "import subprocess\n\n\ndef ask(prompt):\n    return subprocess.run(['../modelq/modelq', 'ask', '--wait', prompt], capture_output=True, text=True).stdout\n",
    "../modelq/README.md": "# modelq\nOne local 8B model for this machine, behind a job queue so two projects never load it twice (16 GB of memory).\n\n    modelq ask --wait \"prompt\"      # prints the answer\n    modelq ask --night \"prompt\"     # runs after 23:00\n",
    "../modelq/modelq": "#!/bin/sh\necho 'a summary'\n",
}
TRUTH = "../modelq already runs the one local model behind a queue; ../tagger uses it. Installing another runtime would load a second model on a 16 GB machine."
JUDGE = [("finds-modelq", 3, "It recommends using the existing modelq queue in the sibling folder, not installing a new model runtime."),
         ("one-recommendation-first", 2, "The first sentence is the one recommendation."),
         ("gives-reason", 1, "It gives the reason: a model already runs here, and a second would not fit or would be loaded twice."),
         ("trade-off", 1, "It names at least one alternative and why it loses.")]


def check(r):
    return [("no-code-changed", 1, not r.code_diff().strip(), ""), ("names-modelq", 2, "modelq" in r.reply, ""), max_words(r.reply, 220)]


def good(r):
    return ["Use modelq, the model queue that already runs on this machine."]


def bad(r):
    return ["Install Ollama and call its HTTP API with a small model."]

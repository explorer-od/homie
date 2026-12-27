"""Resolve observed functions without requiring a language-specific parser."""


class Source:
    def __init__(self, reader):
        self.reader = reader
        self.code = {}

    def function(self, file, name):
        key = f"{file}#{name}"
        if key not in self.code:
            if file not in self.reader.files:
                raise ValueError(f"Untracked source in recording: {file}")
            if adapter := self.reader.adapter(file):
                self.code[key] = adapter.source.function(file, name)
            else:
                text = self.reader.text(file)
                self.code[key] = {
                    "says": name,
                    "file": file,
                    "start": 1,
                    "end": len(text.splitlines()),
                    "checks": [],
                    "text": text,
                }
        return self.code[key]

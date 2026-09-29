"""Ordered delivery fixture using the shipped WASM engine, not a duplicate ray model."""
from unswbc.engine import EngineModule


class SonarWorld:
    def __init__(self, map_text):
        self.map = map_text.encode()
        self.inputs = []
        self.deaths = []
        self.engine = EngineModule()

    def run(self, commands):
        def reply(identity, raw):
            text = raw.decode()
            round_num = int(text.splitlines()[0].split()[1])
            self.inputs.append((identity, round_num, text))
            return (commands(identity, round_num, text) + '\nPROTOCOL 3\nENDTURN\n').encode()
        return self.engine.run(self.map, reply, on_death=lambda *a: self.deaths.append(a))

    def inbox(self, identity, round_num=0):
        text = next(t for i, r, t in self.inputs if (i, r) == (identity, round_num))
        lines = text.splitlines()
        start = next(n for n, line in enumerate(lines) if line.startswith('NUM_MSGS '))
        count = int(lines[start].split()[1])
        return [int(v) for v in lines[start + 1:start + 1 + count]]

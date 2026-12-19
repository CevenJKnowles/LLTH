"""Splits the reasoning stream into reasoning and answer at the end marker."""

MARKER = "</ifm|think>"


def tail_length(text: str) -> int:
    """Length of the longest end of text that could be the start of the marker."""
    for size in range(min(len(MARKER) - 1, len(text)), 0, -1):
        if MARKER.startswith(text[-size:]):
            return size
    return 0


def events(kind: str, text: str) -> list[dict]:
    """One event of the given kind, or none when there is no text."""
    return [{kind: text}] if text else []


class Splitter:
    """Takes reasoning pieces as they arrive; text after the marker is the answer."""

    def __init__(self) -> None:
        self.answering = False
        self.held = ""

    def feed(self, piece: str) -> list[dict]:
        """Return the events for this piece; the end of a possible marker waits."""
        if self.answering:
            return events("text", piece)
        self.held += piece
        if MARKER in self.held:
            before, after = self.held.split(MARKER, 1)
            self.answering, self.held = True, ""
            return events("reasoning", before) + events("text", after)
        cut = len(self.held) - tail_length(self.held)
        send, self.held = self.held[:cut], self.held[cut:]
        return events("reasoning", send)

    def finish(self) -> list[dict]:
        """Release what is still held when the stream ends."""
        send, self.held = self.held, ""
        return events("reasoning", send)

"""What every social platform plugin provides. Instagram is the first; Threads,
LinkedIn, X or YouTube Shorts can be added as new files with the same methods."""


class Platform:
    name = "base"

    def publish(self, post, media_urls, dry_run=True):
        """Publish one post. media_urls: public URLs for each slide (or the video).
        Returns {"media_id": ..., "permalink": ..., "calls": [...]}.
        In dry-run mode, makes no network calls and returns the calls it would make."""
        raise NotImplementedError

    def insights(self, media_id):
        """Return a dict of metrics for one published post."""
        raise NotImplementedError

    def check_ready(self):
        """Return a list of setup problems (missing keys, etc.). Empty means ready."""
        raise NotImplementedError


REGISTRY = {}


def register(cls):
    REGISTRY[cls.name] = cls
    return cls

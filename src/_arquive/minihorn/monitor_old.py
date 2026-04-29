import logging
import time

log = logging.getLogger("monitor")


class SpectrometerMonitor:
    def __init__(self, queue):

        self.queue = queue

        self.spectra = 0
        self.dropped = 0

        self.last = time.time()

    def spectrum(self):

        self.spectra += 1

        now = time.time()

        if now - self.last > 5:
            rate = self.spectra / (now - self.last)

            log.info(
                "rate=%.2f spectra/s queue=%d dropped=%d",
                rate,
                self.queue.qsize(),
                self.dropped,
            )

            self.spectra = 0
            self.last = now

    def drop(self):

        self.dropped += 1

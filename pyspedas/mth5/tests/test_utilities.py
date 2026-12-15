import io
import logging
import sys
import unittest

import loguru
from mth5 import config as mth5_config

from pyspedas.mth5 import utilities
from pyspedas.mth5.utilities import sync_logging


class TestSyncLogging(unittest.TestCase):
    """Tests for sync_logging(). A readable logging handler on a StringIO stands in for the pySPEDAS handler."""

    def setUp(self):
        self.root = logging.getLogger()
        self.saved_level = self.root.level
        self.root.setLevel(logging.INFO)  # a user may have set a higher level with PYSPEDAS_LOGGING_LEVEL
        self.buf = io.StringIO()
        self.handler = logging.StreamHandler(self.buf)  # pySPEDAS-like handler that we can read
        self.handler.setFormatter(logging.Formatter('STD: %(message)s'))  # the prefix shows the message went through logging
        self.root.addHandler(self.handler)
        # console handlers and their streams, so tearDown can undo stdout=True
        self.saved_streams = [(h, h.stream) for h in self.root.handlers if isinstance(h, logging.StreamHandler)]

    def tearDown(self):
        self.root.removeHandler(self.handler)
        for h, s in self.saved_streams:
            h.setStream(s)
        self.root.setLevel(self.saved_level)
        loguru.logger.remove(utilities._loguru_handler_id)  # put the original mth5 handler back
        # mth5_config['handlers'][0] is mth5's own loguru handler settings (sink, level, format, filter)
        utilities._loguru_handler_id = loguru.logger.add(**mth5_config['handlers'][0])

    def test01_mth5_message_uses_pyspedas_handler(self):
        """After sync_logging(), an mth5 (loguru) message is written by the logging handler."""
        sync_logging()
        loguru.logger.info("from mth5")
        self.assertIn("STD: from mth5", self.buf.getvalue())

    def test02_follows_logging_level(self):
        """At logging level ERROR, both mth5 (loguru) and pySPEDAS (logging) info messages are hidden and errors shown."""
        sync_logging()
        self.root.setLevel(logging.ERROR)
        loguru.logger.info("quiet loguru")
        logging.info("quiet logging")
        loguru.logger.error("loud loguru")
        logging.error("loud logging")
        out = self.buf.getvalue()
        self.assertNotIn("quiet loguru", out)
        self.assertNotIn("quiet logging", out)
        self.assertIn("loud loguru", out)
        self.assertIn("loud logging", out)

    def test03_stdout_moves_only_stderr_handlers(self):
        """stdout=True moves a handler writing to stderr to stdout; a handler on another stream is not moved."""
        err = logging.StreamHandler(sys.stderr)
        self.root.addHandler(err)
        self.saved_streams.append((err, sys.stderr))  # restored in tearDown
        sync_logging(stdout=True)
        self.root.removeHandler(err)
        self.assertIs(err.stream, sys.stdout)  # the stderr handler was moved
        self.assertIs(self.handler.stream, self.buf)  # the handler on another stream was not

    def test04_sink_false_keeps_loguru(self):
        """sink=False does not replace the mth5 loguru handler."""
        handler_id = utilities._loguru_handler_id
        sync_logging(sink=False)
        self.assertEqual(utilities._loguru_handler_id, handler_id)


if __name__ == '__main__':
    unittest.main()

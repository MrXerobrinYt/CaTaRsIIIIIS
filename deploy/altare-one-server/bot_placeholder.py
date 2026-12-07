"""Temporary CATARSIS Discord bot placeholder.

This process intentionally does not connect to Discord until a real bot
implementation and DISCORD_TOKEN are supplied.
"""
import asyncio
import logging
import signal

logging.basicConfig(
    level=logging.INFO,
    format="[BOT-PLACEHOLDER] %(asctime)s %(levelname)s %(message)s",
)

async def main():
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, stop.set)
        except NotImplementedError:
            pass

    logging.info("Placeholder is running. No Discord connection is attempted.")
    logging.info("Replace this module when the real CATARSIS bot repository is provided.")
    await stop.wait()
    logging.info("Placeholder stopped cleanly.")

if __name__ == "__main__":
    asyncio.run(main())

import asyncio


class SubprocessRunner:
    @staticmethod
    async def run_subprocess(command: str, *args):
        """Run a subprocess asynchronously."""
        process = await asyncio.create_subprocess_exec(command, *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        stdout, stderr = await process.communicate()
        return stdout.decode(), stderr.decode()

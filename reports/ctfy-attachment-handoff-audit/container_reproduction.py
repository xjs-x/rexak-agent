"""Synthetic wire-level test inside a NEW network-disabled Kali container."""
import asyncio
import hashlib
import json
import tempfile
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import httpx
from fastapi import FastAPI
from workbench_executor.execution_api import create_router
from workbench_executor.ledger import Ledger
from workbench_executor._generated.contracts.execution_runtime import InputFileArguments, execution_request_digest


async def main():
    with tempfile.TemporaryDirectory(prefix="attachment-audit-") as tmp:
        root = Path(tmp)
        ledger = Ledger(root / "ledger.db")
        await ledger.open()
        session, run, worker = str(uuid4()), str(uuid4()), uuid4()
        await ledger.sync_fence(session_id=session, run_id=run, owner="audit", owner_generation=1,
            control_version=0, expected_seq=None, revocations=[])
        state = SimpleNamespace(ledger=ledger, settings=SimpleNamespace(workspace_root=root / "workspaces"),
            execution_admission_lock=asyncio.Lock(), execution_available=True,
            command_runtime=SimpleNamespace(_ensure_disk_headroom=lambda: None))
        app = FastAPI()
        app.include_router(create_router(lambda: state, lambda: None))
        results = []
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://executor") as client:
            for name, raw in [("small.txt", b"line1\r\nline2\n"),
                ("special.json", '{"text":"中文\\n"}\n'.encode()),
                ("small.xml", b'<root a="x">\n&amp;</root>'),
                ("large.circ", b'<root>' + b'x' * 80000 + b'</root>'),
                ("large.bin", bytes(range(256)) * 4096)]:
                args = InputFileArguments(attachment_id=uuid4(), filename=name, sha256=hashlib.sha256(raw).hexdigest(),
                    byte_size=len(raw), worker_workspace_id=worker).model_dump(mode="json")
                env = dict(operation_id=str(uuid4()), session_id=session, run_id=run,
                    action="materialize_attachment", arguments=args, tool_call_id="audit:"+name,
                    owner_generation=1, dispatch_control_version=0, session_control_seq=1,
                    delegation_id=str(worker), delegation_revision=1,
                    request_digest=execution_request_digest("materialize_attachment", args))
                headers = {"X-Execution-Envelope": json.dumps(env)}
                url = "/execution/v1/input-files/"+env["operation_id"]
                response = await client.put(url, content=raw, headers=headers)
                assert response.status_code == 200, response.text
                receipt = response.json()
                path = root / "workspaces" / session / ".rexak/workers" / str(worker) / receipt["input_file"]["relative_path"]
                assert path.read_bytes() == raw
                replay = await client.put(url, content=raw, headers=headers)
                assert replay.status_code == 200
                assert path.read_bytes() == raw
                results.append(dict(filename=name, bytes=len(raw), sha256=args["sha256"],
                    exact=True, replay=True, relative_path=receipt["input_file"]["relative_path"]))
        await ledger.close()
        print(json.dumps(dict(network="none", synthetic=True, production_session_access=False, files=results)))


asyncio.run(main())

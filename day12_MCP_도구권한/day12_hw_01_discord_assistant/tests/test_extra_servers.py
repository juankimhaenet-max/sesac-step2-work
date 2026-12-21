"""심화 도구 등록 및 이미지 입력 검증. 실제 생성은 실행하지 않는다."""
import asyncio
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
HERE=Path(__file__).resolve().parents[1]
async def main():
 with TemporaryDirectory() as directory:
  for filename,expected in [("assistant_server.py","search_videos"),("image_server.py","generate_image")]:
   async with Client(StdioTransport(command=sys.executable,args=[str(HERE/filename)],cwd=str(HERE),
                     env={"ASSISTANT_TODO_DB_PATH":str(Path(directory)/"todos.db")})) as client:
    tools=await client.list_tools()
    tool=next(t for t in tools if t.name==expected)
    print(tool.name,tool.input_schema)
    if expected=="generate_image":
     assert tool.annotations.read_only_hint is False
     assert tool.annotations.destructive_hint is False
     result=await client.call_tool(expected,{"prompt":"테스트","filename":"../outside"})
     assert "[오류]" in result.content[0].text
     print("잘못된 파일 이름 차단:",result.content[0].text)
 print("심화 도구 등록 테스트 통과")
asyncio.run(main())

"""기존 배너를 알림 채널에 실제 첨부하고 응답을 확인한다."""
import asyncio,json,sys
from pathlib import Path
from dotenv import dotenv_values
from fastmcp import Client
from fastmcp.client.transports import StdioTransport
HERE=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(HERE.parent/"utils"))
from env_tools import find_env
async def main():
 values=dotenv_values(find_env(HERE))
 async with Client(StdioTransport(command=sys.executable,args=[str(HERE/"assistant_server.py")],
                   cwd=str(HERE),env={"DISCORD_TOKEN":values["DISCORD_TOKEN"]})) as c:
  result=await c.call_tool("send_file",{"channelId":values["DISCORD_ALERT_CHANNEL_ID"],
              "file_path":"study-notice-banner-2.png","message":"스터디 공지 배너 파일 첨부 테스트"})
  sent=json.loads(result.content[0].text)
  assert sent["attachments"]
  print("첨부 확인:",sent["message_id"],sent["attachments"][0]["filename"])
asyncio.run(main())

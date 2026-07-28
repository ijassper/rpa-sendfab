import requests
import json 
from pprint import pprint
import pandas as pd
http://bigdataquery.datalake.samsung.net/api_auth/v1/tokens/login
base_url = f"http://bigdataquery.datalake.samsung.net"

headers = {
  "Content -Type" : "application/json",  
}

##로그인 수행 및 토큰 발급 요청"
payload = {
  "name : "jy81.you",  # AD계정 아이디
  "password" :   "asad8520!" # AD계정 비밀번호
}

response = requests.request(
  method = "POST",
  url = f"{base_url}/api_auth/v1/tokens/login",
  data = json.dumps(payload, default=str),
  headers = headers,
  verify = False,
)
data = response.json()
pprint(df) # data인지 확인

##Table_index정보 조회 ##
response = requests.request(
  method = "GET" ,
  url = f"/{base_url}/api/query/v1/projects/{project_id}/queries/realtimedb/tables/{table_name}/index",
  headers = headers,
  verify = False,
)
data = response.json()
pprint(data)

##데이터 조회##
params = {
  "show_sql" : True  #기본 False, True 시 쿼리에 사용된 SQL문 출력
}

payload = {
  "query" : {
    "select" : ["*"],
    "table_name" : "smicdc_p2.trackinprevent",
    "filter" : {"step": {"$eq": "RWAF100R07"},
      "process": {"$eq": "RKAF"},
      "eqpid" : {"$eq": "MAFB591"},
      "chamberid" : {"$eq": "_"}
    },
    "target" = "realtimedb"
  }
} # payload 닫는 위치

response = requests.request(
  method = "POST" ,
  url = f"/{base_url}/api/query/v1/projects/{project_id}/queries",
  headers = headers,
  params = params,
  data = json.dumps(payload, default=str),
  verify=False,
)
data = response.json()
pprint(data)

##[선택사항] 수집한 데이터를 pandas DataFarams으로 변환 ##
df = pd.DataFrame(
        data = data.get("data"), columns=data.get("schema").get("columns").get("names"),
)
print(df)

# 원하는 테이블과 컬럼 조건을 식별하면  여기 playload에 쿼리 조건을 작성하시고 제출하시면 됩니다 
# 그럼 결과가 바로 나오고요 pandas데이터프레임으로 변환해서 보시면 되겠습니다

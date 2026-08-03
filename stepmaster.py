import streamlit as st
import requests
import json
import pandas as pd
import urllib3
import os
from dotenv import load_dotenv

# 1. 보안 경고 무시 및 설정 로드
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv()

st.set_page_config(page_title="Samsung Datalake Pro", layout="wide")

# --- 설정 정보 ---
BASE_URL = "http://bigdataquery.datalake.samsung.net"
PROJECT_ID = "default"

# --- [세션 상태 초기화] 토큰 등을 메모리에 저장 ---
if 'access_token' not in st.session_state:
    st.session_state.access_token = None
if 'refresh_token' not in st.session_state:
    st.session_state.refresh_token = None

# --- [함수 1] 로그인 ---
def login(username, password):
    url = f"{BASE_URL}/api/auth/v1/tokens/login"
    payload = {"name": username, "password": password}
    headers = {"Content-Type": "application/json"}
    
    try:
        response = requests.post(url, data=json.dumps(payload), headers=headers, verify=False, timeout=10)
        if response.status_code == 200:
            res_data = response.json()
            st.session_state.access_token = res_data.get("access_token")
            st.session_state.refresh_token = res_data.get("refresh_token")
            return True
        return False
    except Exception as e:
        st.error(f"접속 오류: {e}")
        return False

# --- [함수 2] 토큰 갱신 (401 에러 대비) ---
def refresh_access_token():
    url = f"{BASE_URL}/api/auth/v1/tokens/refresh"
    headers = {"Authorization": f"Bearer {st.session_state.refresh_token}"}
    
    try:
        response = requests.get(url, headers=headers, verify=False)
        if response.status_code == 200:
            st.session_state.access_token = response.json().get("access_token")
            return True
        return False
    except:
        return False

# --- [함수 3] 데이터 조회 (자동 갱신 로직 포함) ---
def run_query(table_name, step, process, eqpid):
    url = f"{BASE_URL}/api/query/v1/projects/{PROJECT_ID}/queries"
    
    payload = {
        "query": {
            "select": ["*"],
            "table_name": table_name,
            "filter": {
                "step": {"$eq": step},
                "process": {"$eq": process},
                "eqpid": {"$eq": eqpid},
                "chamberid": {"$eq": "_"}
            },
            "target": "realtimedb"
        }
    }
    params = {"show_sql": True}
    
    # 헤더 생성
    def get_headers():
        return {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {st.session_state.access_token}"
        }

    # 첫 번째 시도
    response = requests.post(url, headers=get_headers(), params=params, data=json.dumps(payload), verify=False)
    
    # 401(토큰만료) 발생 시 갱신 후 재시도
    if response.status_code == 401:
        if refresh_access_token():
            response = requests.post(url, headers=get_headers(), params=params, data=json.dumps(payload), verify=False)
    
    if response.status_code == 200:
        return response.json()
    else:
        st.error(f"조회 실패: {response.status_code}")
        return None

# --- [UI 화면 구성] ---
st.title("🏭 Datalake 실시간 데이터 분석 (Auto-Refresh)")

# 사이드바: 로그인 제어
with st.sidebar:
    st.header("🔐 인증 센터")
    user_id = st.text_input("AD 아이디", value=os.getenv("AD_ID", "jy81.you"))
    user_pw = st.text_input("비밀번호", type="password")
    
    if st.button("Datalake 로그인"):
        if login(user_id, user_pw):
            st.success("로그인 성공!")
        else:
            st.error("로그인 실패")

# 로그인 되었을 때만 검색창 보여주기
if st.session_state.access_token:
    with st.form("search_form"):
        st.subheader("🔍 공정 데이터 검색")
        t_name = st.text_input("TABLE NAME", value="smicdc_p2.trackinprevent")
        
        c1, c2, c3 = st.columns(3)
        with c1: in_step = st.text_input("STEP", value="RWAF100R07")
        with c2: in_process = st.text_input("PROCESS", value="RKAF")
        with c3: in_eqpid = st.text_input("EQP ID", value="MAFB591")
        
        submitted = st.form_submit_button("데이터 조회")

    if submitted:
        with st.spinner("데이터를 가져오는 중..."):
            result = run_query(t_name, in_step, in_process, in_eqpid)
            
            if result:
                # 데이터프레임 변환
                try:
                    cols = result.get("schema").get("columns").get("names")
                    rows = result.get("data")
                    df = pd.DataFrame(data=rows, columns=cols)
                    
                    st.success(f"📊 {len(df)}건 로드 완료")
                    st.dataframe(df, use_container_width=True)
                    
                    # 다운로드 버튼
                    csv = df.to_csv(index=False, encoding='utf-8-sig').encode('utf-8-sig')
                    st.download_button("📥 CSV 다운로드", data=csv, file_name="datalake_export.csv")
                except Exception as e:
                    st.error(f"데이터 처리 중 오류: {e}")
                    st.json(result)
else:
    st.warning("사이드바에서 먼저 로그인을 진행해 주세요.")

import streamlit as st
import requests
import json
import pandas as pd
import urllib3

# SSL 경고 메시지 숨김 (verify=False 사용 시 발생하는 경고 차단)
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 페이지 기본 설정
st.set_page_config(
    page_title="BigData Query Dashboard",
    page_icon="📊",
    layout="wide"
)

BASE_URL = "http://bigdataquery.datalake.ss.net"

# -----------------------------------------------------------------------------
# 세션 상태(Session State) 초기화
# -----------------------------------------------------------------------------
if "auth_token" not in st.session_state:
    st.session_state["auth_token"] = None

# -----------------------------------------------------------------------------
# 사이드바: 로그인 및 API 접속 정보
# -----------------------------------------------------------------------------
st.sidebar.title("🔐 API 인증 설정")

user_name = st.sidebar.text_input("AD 계정 ID", value="", placeholder="예: john.doe")
user_pw = st.sidebar.text_input("AD 계정 비밀번호", type="password")
project_id = st.sidebar.text_input("Project ID", value="my_project_id")

if st.sidebar.button("🔑 로그인 및 토큰 발급"):
    if not user_name or not user_pw:
        st.sidebar.error("아이디와 비밀번호를 모두 입력해주세요.")
    else:
        login_url = f"{BASE_URL}/api_auth/v1/tokens/login"
        headers = {"Content-Type": "application/json"}
        payload = {
            "name": user_name,
            "password": user_pw
        }
        
        try:
            with st.spinner("로그인 중..."):
                response = requests.post(
                    url=login_url,
                    data=json.dumps(payload, default=str),
                    headers=headers,
                    verify=False,
                    timeout=10
                )
            
            if response.status_code == 200:
                res_data = response.json()
                # API 응답에서 토큰 추출 (응답 구조에 따라 token 필드명 수정 가능)
                st.session_state["auth_token"] = res_data.get("token") or res_data.get("access_token")
                st.sidebar.success("로그인 성공!")
            else:
                st.sidebar.error(f"로그인 실패 (HTTP {response.status_code}): {response.text}")
        except Exception as e:
            st.sidebar.error(f"접속 에러: {str(e)}")

# 로그인 상태 표시
if st.session_state["auth_token"]:
    st.sidebar.info("🟢 토큰 보유 중 (인증 완료)")
else:
    st.sidebar.warning("🔴 인증되지 않음 (사이드바에서 먼저 로그인하세요)")

# -----------------------------------------------------------------------------
# 메인 화면: 데이터 조회 및 시각화
# -----------------------------------------------------------------------------
st.title("📊 BigData Query 실시간 데이터 조회")

# 데이터 조회용 조건 폼
with st.form("query_form"):
    st.subheader("1. 조회 조건 설정")
    
    col1, col2 = st.columns(2)
    with col1:
        table_name = st.text_input("테이블명 (Table Name)", value="smicdc_p2.trackinprevent")
        step_val = st.text_input("STEP 필터", value="RWAF100R07")
        process_val = st.text_input("PROCESS 필터", value="RKAF")
    
    with col2:
        eqpid_val = st.text_input("EQPID 필터", value="MAFB591")
        chamber_val = st.text_input("CHAMBERID 필터", value="_")
        show_sql = st.checkbox("SQL 구문 출력 (show_sql)", value=True)
        
    submit_button = st.form_submit_button("🔍 데이터 조회 실행")

# -----------------------------------------------------------------------------
# 데이터 요청 및 결과 처리
# -----------------------------------------------------------------------------
if submit_button:
    if not st.session_state["auth_token"]:
        st.error("사이드바에서 먼저 로그인을 진행해 주세요.")
    elif not project_id:
        st.error("Project ID를 입력해 주세요.")
    else:
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {st.session_state['auth_token']}"  # 토큰 헤더 추가
        }
        
        query_url = f"{BASE_URL}/api/query/v1/projects/{project_id}/queries"
        params = {"show_sql": show_sql}
        
        # 문법 오류 수정 완료: "target" = "realtimedb" -> "target": "realtimedb"
        payload = {
            "query": {
                "select": ["*"],
                "table_name": table_name,
                "filter": {
                    "step": {"$eq": step_val},
                    "process": {"$eq": process_val},
                    "eqpid": {"$eq": eqpid_val},
                    "chamberid": {"$eq": chamber_val}
                },
                "target": "realtimedb"
            }
        }
        
        try:
            with st.spinner("빅데이터 레이크에서 데이터를 조회하는 중..."):
                response = requests.post(
                    url=query_url,
                    headers=headers,
                    params=params,
                    data=json.dumps(payload, default=str),
                    verify=False,
                    timeout=30
                )
            
            if response.status_code == 200:
                res_json = response.json()
                
                # SQL 추출 및 표시
                if show_sql and "sql" in res_json:
                    st.subheader("📄 실행된 SQL")
                    st.code(res_json.get("sql"), language="sql")
                
                # Pandas DataFrame 변환
                data_rows = res_json.get("data", [])
                schema_info = res_json.get("schema", {}).get("columns", {}).get("names", [])
                
                if data_rows:
                    if schema_info:
                        df = pd.DataFrame(data=data_rows, columns=schema_info)
                    else:
                        df = pd.DataFrame(data=data_rows)
                    
                    st.subheader(f"📈 조회 결과 (총 {len(df)} 건)")
                    
                    # 요약 지표 (Metrics)
                    m_col1, m_col2, m_col3 = st.columns(3)
                    m_col1.metric("총 레코드 수", f"{len(df):,} 개")
                    m_col2.metric("컬럼 수", f"{len(df.columns)} 개")
                    m_col3.metric("조회 상태", "SUCCESS")
                    
                    # 데이터 테이블 표시
                    st.dataframe(df, use_container_width=True)
                    
                    # CSV 다운로드 버튼
                    csv_data = df.to_csv(index=False, encoding="utf-8-sig")
                    st.download_button(
                        label="📥 CSV 파일로 다운로드",
                        data=csv_data,
                        file_name=f"query_result_{step_val}.csv",
                        mime="text/csv"
                    )
                else:
                    st.warning("조회된 데이터가 없습니다 (0 rows returned).")
                    
            else:
                st.error(f"데이터 조회 실패 (HTTP {response.status_code})")
                st.json(response.json() if response.text else response.text)
                
        except Exception as e:
            st.error(f"요청 중 오류가 발생했습니다: {str(e)}")

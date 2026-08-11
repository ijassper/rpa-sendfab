import tkinter as tk
from tkinter import ttk, messagebox
import requests
import json
import pandas as pd
import urllib3
import os
from dotenv import load_dotenv

# 1. 보안 경고 무시
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
load_dotenv()

class DatalakeGuiApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Samsung Datalake Data Tool (Local)")
        self.root.geometry("1000x700")

        # 상태 저장용 변수
        self.access_token = None
        self.refresh_token = None
        self.base_url = "http://bigdataquery.datalake.samsung.net"
        self.project_id = "default"

        self.setup_ui()

    def setup_ui(self):
        # --- [1] 로그인 섹션 ---
        login_frame = ttk.LabelFrame(self.root, text=" 🔐 AD 인증 ")
        login_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(login_frame, text="AD ID:").grid(row=0, column=0, padx=5, pady=5)
        self.ent_user = ttk.Entry(login_frame)
        self.ent_user.insert(0, os.getenv("AD_ID", "jy81.you"))
        self.ent_user.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(login_frame, text="PW:").grid(row=0, column=2, padx=5, pady=5)
        self.ent_pw = ttk.Entry(login_frame, show="*")
        self.ent_pw.grid(row=0, column=3, padx=5, pady=5)

        self.btn_login = ttk.Button(login_frame, text="Datalake 로그인", command=self.handle_login)
        self.btn_login.grid(row=0, column=4, padx=10, pady=5)

        # --- [2] 검색 조건 섹션 ---
        search_frame = ttk.LabelFrame(self.root, text=" 🔍 검색 조건 ")
        search_frame.pack(fill="x", padx=10, pady=5)

        ttk.Label(search_frame, text="Table:").grid(row=0, column=0, padx=5, pady=5)
        self.ent_table = ttk.Entry(search_frame, width=30)
        self.ent_table.insert(0, "smicdc_p2.trackinprevent")
        self.ent_table.grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(search_frame, text="STEP:").grid(row=0, column=2, padx=5, pady=5)
        self.ent_step = ttk.Entry(search_frame)
        self.ent_step.insert(0, "RWAF100R07")
        self.ent_step.grid(row=0, column=3, padx=5, pady=5)

        ttk.Label(search_frame, text="EQP ID:").grid(row=1, column=0, padx=5, pady=5)
        self.ent_eqp = ttk.Entry(search_frame)
        self.ent_eqp.insert(0, "MAFB591")
        self.ent_eqp.grid(row=1, column=1, padx=5, pady=5)

        self.btn_search = ttk.Button(search_frame, text="데이터 조회", command=self.handle_query, state="disabled")
        self.btn_search.grid(row=1, column=4, padx=10, pady=5)

        # --- [3] 결과 표시 섹션 (표) ---
        result_frame = ttk.LabelFrame(self.root, text=" 📊 조회 결과 ")
        result_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # Treeview (표) 생성
        self.tree = ttk.Treeview(result_frame, show="headings")
        self.tree.pack(side="left", fill="both", expand=True)

        # 스크롤바 추가
        scrollbar = ttk.Scrollbar(result_frame, orient="vertical", command=self.tree.yview)
        scrollbar.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=scrollbar.set)

    # --- API 로직들 ---
    def handle_login(self):
        url = f"{self.base_url}/api_auth/v1/tokens/login"
        payload = {"name": self.ent_user.get(), "password": self.ent_pw.get()}
        
        try:
            resp = requests.post(url, data=json.dumps(payload), headers={"Content-Type": "application/json"}, verify=False)
            if resp.status_code == 200:
                data = resp.json()
                self.access_token = data.get("access_token")
                self.refresh_token = data.get("refresh_token")
                messagebox.showinfo("성공", "Datalake 인증에 성공했습니다!")
                self.btn_search.config(state="normal")
            else:
                messagebox.showerror("실패", f"로그인 실패: {resp.status_code}")
        except Exception as e:
            messagebox.showerror("오류", f"접속 중 오류 발생: {e}")

    def refresh_token_logic(self):
        url = f"{self.base_url}/api_auth/v1/tokens/refresh"
        headers = {"Authorization": f"Bearer {self.refresh_token}"}
        resp = requests.get(url, headers=headers, verify=False)
        if resp.status_code == 200:
            self.access_token = resp.json().get("access_token")
            return True
        return False

    def handle_query(self):
        url = f"{self.base_url}/api/query/v1/projects/{self.project_id}/queries"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.access_token}"
        }
        payload = {
            "query": {
                "select": ["*"],
                "table_name": self.ent_table.get(),
                "filter": {
                    "step": {"$eq": self.ent_step.get()},
                    "eqpid": {"$eq": self.ent_eqp.get()},
                    "chamberid": {"$eq": "_"}
                },
                "target": "realtimedb"
            }
        }

        resp = requests.post(url, headers=headers, data=json.dumps(payload), verify=False)
        
        # 토큰 만료 시 자동 갱신 후 재시도
        if resp.status_code == 401:
            if self.refresh_token_logic():
                headers["Authorization"] = f"Bearer {self.access_token}"
                resp = requests.post(url, headers=headers, data=json.dumps(payload), verify=False)

        if resp.status_code == 200:
            result = resp.json()
            self.display_data(result)
        else:
            messagebox.showerror("조회 실패", f"에러 코드: {resp.status_code}")

    def display_data(self, json_result):
        # 표 초기화
        for item in self.tree.get_children():
            self.tree.delete(item)

        cols = json_result.get("schema").get("columns").get("names")
        rows = json_result.get("data")

        # 컬럼 설정
        self.tree["columns"] = cols
        for col in cols:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=100)

        # 데이터 삽입
        for row in rows:
            self.tree.insert("", "end", values=row)

if __name__ == "__main__":
    root = tk.Tk()
    app = DatalakeGuiApp(root)
    root.mainloop()

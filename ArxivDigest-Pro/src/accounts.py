"""个人账号：邮箱 + 6 位验证码自助注册/登录（无人工审批），昵称与头像可改。

设计要点
* 注册即登录：输入邮箱 → 服务端自动发 6 位密钥 → 校验通过即创建账号并登录；
* 发信优先用已授权的 Gmail API，其次 SMTP，最后写入本机收件箱；
  若三种通道都不可用，接口会返回一次性验证码并在界面提示（仅本机可用，避免卡死）；
* 账号令牌是 HMAC 签名的自包含 token，重启不失效，便于多端同步画像与推荐流。
"""
import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import threading
from typing import Any, Dict, List, Optional

CODE_TTL_SECONDS = 10 * 60
MAX_ATTEMPTS = 6
TOKEN_TTL_SECONDS = 60 * 60 * 24 * 30
AVATAR_EMOJIS = ["🦊", "🐼", "🐳", "🦉", "🐙", "🦄", "🐧", "🦋", "🌱", "🌊", "⚡", "🪐", "🎓", "🧪", "🧠", "💡"]


def _now() -> datetime.datetime:
    return datetime.datetime.now()


def _fmt(dt: datetime.datetime) -> str:
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$", (email or "").strip()))


class AccountStore:
    def __init__(self, data_dir: str) -> None:
        self.data_dir = data_dir
        self.path = os.path.join(data_dir, "accounts.json")
        self.secret_path = os.path.join(data_dir, "account_secret.txt")
        self.avatar_dir = os.path.join(data_dir, "avatars")
        self._lock = threading.Lock()
        os.makedirs(self.avatar_dir, exist_ok=True)
        if not os.path.exists(self.path):
            self._write({"users": {}, "codes": {}})
        if not os.path.exists(self.secret_path):
            with open(self.secret_path, "w", encoding="utf-8") as f:
                f.write(secrets.token_hex(32))
            try:
                os.chmod(self.secret_path, 0o600)
            except OSError:
                pass

    # ---------------- io ----------------
    def _secret(self) -> bytes:
        try:
            with open(self.secret_path, "r", encoding="utf-8") as f:
                return f.read().strip().encode()
        except Exception:
            return b"adp-fallback-secret"

    def _read(self) -> Dict[str, Any]:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                data.setdefault("users", {})
                data.setdefault("codes", {})
                return data
        except Exception:
            pass
        return {"users": {}, "codes": {}}

    def _write(self, data: Dict[str, Any]) -> None:
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)

    # ---------------- tokens ----------------
    def _sign(self, payload: str) -> str:
        sig = hmac.new(self._secret(), payload.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(sig).decode().rstrip("=")

    def issue_token(self, email: str) -> str:
        exp = int(_now().timestamp()) + TOKEN_TTL_SECONDS
        payload = f"{email}|{exp}"
        raw = f"{payload}|{self._sign(payload)}"
        return base64.urlsafe_b64encode(raw.encode()).decode().rstrip("=")

    def parse_token(self, token: str) -> str:
        """返回邮箱；无效返回空串。"""
        try:
            padded = token + "=" * (-len(token) % 4)
            raw = base64.urlsafe_b64decode(padded.encode()).decode()
            email, exp, sig = raw.rsplit("|", 2)
            if int(exp) < int(_now().timestamp()):
                return ""
            if not hmac.compare_digest(sig, self._sign(f"{email}|{exp}")):
                return ""
            return email
        except Exception:
            return ""

    # ---------------- codes ----------------
    def issue_code(self, email: str) -> Dict[str, Any]:
        email = email.strip().lower()
        if not valid_email(email):
            raise ValueError("邮箱格式不正确")
        code = f"{secrets.randbelow(900000) + 100000}"
        expires = (_now() + datetime.timedelta(seconds=CODE_TTL_SECONDS)).timestamp()

        def _apply(data: Dict[str, Any]) -> None:
            data["codes"][email] = {"code": code, "expires": expires, "attempts": 0, "issued_at": _fmt(_now())}

        with self._lock:
            data = self._read()
            _apply(data)
            self._write(data)
        return {"email": email, "code": code, "expires_in": CODE_TTL_SECONDS}

    def verify_code(self, email: str, code: str) -> Dict[str, Any]:
        email = (email or "").strip().lower()
        code = (code or "").strip()
        with self._lock:
            data = self._read()
            rec = (data.get("codes") or {}).get(email)
            if not rec:
                raise ValueError("请先获取验证码")
            if float(rec.get("expires", 0)) < _now().timestamp():
                data["codes"].pop(email, None)
                self._write(data)
                raise ValueError("验证码已过期，请重新获取")
            if int(rec.get("attempts", 0)) >= MAX_ATTEMPTS:
                data["codes"].pop(email, None)
                self._write(data)
                raise ValueError("尝试次数过多，请重新获取验证码")
            if not hmac.compare_digest(str(rec.get("code", "")), code):
                rec["attempts"] = int(rec.get("attempts", 0)) + 1
                self._write(data)
                left = MAX_ATTEMPTS - rec["attempts"]
                raise ValueError(f"验证码不正确，还可以再试 {max(0, left)} 次")

            user = (data.get("users") or {}).get(email)
            created = False
            if not user:
                uid = "u" + secrets.token_hex(6)
                nickname = email.split("@")[0][:20]
                user = {
                    "id": uid,
                    "email": email,
                    "name": nickname,
                    "avatar_emoji": AVATAR_EMOJIS[abs(hash(email)) % len(AVATAR_EMOJIS)],
                    "avatar_file": "",
                    "bio": "",
                    "created_at": _fmt(_now()),
                    "last_login": _fmt(_now()),
                    "login_count": 1,
                }
                data["users"][email] = user
                created = True
            else:
                user["last_login"] = _fmt(_now())
                user["login_count"] = int(user.get("login_count", 0)) + 1
            data["codes"].pop(email, None)
            self._write(data)
        return {"user": user, "created": created, "token": self.issue_token(email)}

    # ---------------- profile ----------------
    def get_user(self, email: str) -> Dict[str, Any]:
        with self._lock:
            return dict((self._read().get("users") or {}).get((email or "").lower()) or {})

    def update_user(self, email: str, name: Optional[str] = None, avatar_emoji: Optional[str] = None,
                    bio: Optional[str] = None, disciplines_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        email = (email or "").strip().lower()

        def _apply(data: Dict[str, Any]) -> None:
            user = (data.get("users") or {}).get(email)
            if not user:
                raise ValueError("账号不存在")
            if name is not None:
                clean = str(name).strip()[:24]
                if not clean:
                    raise ValueError("昵称不能为空")
                user["name"] = clean
            if avatar_emoji is not None:
                if avatar_emoji and avatar_emoji not in AVATAR_EMOJIS:
                    raise ValueError("头像不在可选列表内")
                user["avatar_emoji"] = avatar_emoji
                if avatar_emoji:
                    user["avatar_file"] = ""
            if bio is not None:
                user["bio"] = str(bio).strip()[:200]
            if disciplines_data is not None:
                user["research"] = disciplines_data
            user["updated_at"] = _fmt(_now())

        with self._lock:
            data = self._read()
            _apply(data)
            self._write(data)
        return self.get_user(email)

    def save_avatar_image(self, email: str, data_url: str) -> Dict[str, Any]:
        """接受 data:image/png;base64,...，落盘为 data/avatars/<uid>.png。"""
        email = (email or "").strip().lower()
        user = self.get_user(email)
        if not user:
            raise ValueError("账号不存在")
        if not data_url.startswith("data:image/"):
            raise ValueError("头像必须是图片")
        try:
            header, b64 = data_url.split(",", 1)
        except ValueError:
            raise ValueError("图片格式不正确")
        ext = "png"
        if "jpeg" in header or "jpg" in header:
            ext = "jpg"
        raw = base64.b64decode(b64, validate=False)
        if len(raw) > 3 * 1024 * 1024:
            raise ValueError("头像不能超过 3MB")
        fname = f"{user['id']}.{ext}"
        with open(os.path.join(self.avatar_dir, fname), "wb") as f:
            f.write(raw)

        def _apply(data: Dict[str, Any]) -> None:
            u = (data.get("users") or {}).get(email)
            if u:
                u["avatar_file"] = fname
                u["updated_at"] = _fmt(_now())

        with self._lock:
            data = self._read()
            _apply(data)
            self._write(data)
        return self.get_user(email)

    def avatar_path(self, uid: str) -> str:
        safe = os.path.basename(uid)
        for ext in ("png", "jpg"):
            p = os.path.join(self.avatar_dir, f"{safe}.{ext}")
            if os.path.isfile(p):
                return p
        return ""

    def public(self, email: str) -> Dict[str, Any]:
        u = self.get_user(email)
        if not u:
            return {}
        u = dict(u)
        u.pop("email", None)
        u["email_masked"] = re.sub(r"^(.).*(@.*)$", r"\1***\2", self.get_user(email).get("email", ""))
        return u

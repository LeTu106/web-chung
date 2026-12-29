"use client";
import { useState } from "react";
import { call } from "@/lib/api";

export default function LoginPage() {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await call("/login", { method: "POST", body: { password } });
      window.location.assign("/");
    } catch (err) { setError((err as Error).message); setBusy(false); }
  };
  return (
    <main className="login">
      <form onSubmit={submit}>
        <h1>Đăng nhập</h1>
        <label htmlFor="pw">Mật khẩu</label>
        <input id="pw" type="password" autoComplete="current-password" autoFocus required value={password} onChange={(e) => setPassword(e.target.value)} />
        {error && <p className="warn" role="alert">{error}</p>}
        <button className="primary" disabled={busy}>Vào bảng giá</button>
      </form>
    </main>
  );
}

"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { apiRequest } from "@/lib/api";

export default function RegisterPage() {
  const router = useRouter();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await apiRequest("/auth/register", {
        method: "POST",
        body: JSON.stringify({ full_name: fullName, email, password }),
      });
      router.push("/login");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Register fail hua");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="min-h-screen flex items-center justify-center bg-gray-50 p-4">
      <form onSubmit={handleSubmit} className="w-full max-w-md bg-white p-8 rounded-2xl shadow space-y-4">
        <h1 className="text-2xl font-bold">Business Account Banayein</h1>
        {error && <p className="text-red-600 text-sm">{error}</p>}
        <input placeholder="Aap ka naam" value={fullName}
          onChange={(e) => setFullName(e.target.value)} className="w-full border rounded-lg p-3" required />
        <input type="email" placeholder="Email" value={email}
          onChange={(e) => setEmail(e.target.value)} className="w-full border rounded-lg p-3" required />
        <input type="password" placeholder="Password (kam az kam 8 characters)" value={password}
          onChange={(e) => setPassword(e.target.value)} className="w-full border rounded-lg p-3" required />
        <button type="submit" disabled={loading}
          className="w-full bg-green-600 text-white py-3 rounded-lg font-semibold disabled:opacity-50">
          {loading ? "Register ho raha hai..." : "Register"}
        </button>
        <p className="text-sm text-center">
          Pehle se account hai? <Link href="/login" className="text-green-700 underline">Login karein</Link>
        </p>
      </form>
    </main>
  );
}

"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { motion } from "framer-motion";
import { toast } from "sonner";
import { Eye, EyeOff, UserPlus, Brain, Loader2 } from "lucide-react";
import { registerUser } from "@/lib/auth";
import { AxiosError } from "axios";

export default function RegisterPage() {
  const router = useRouter();
  const [formData, setFormData] = useState({
    email: "",
    username: "",
    password: "",
    full_name: "",
  });
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    setFormData({ ...formData, [e.target.name]: e.target.value });
  };

  const passwordStrength = (pwd: string) => {
    if (!pwd) return 0;
    let strength = 0;
    if (pwd.length >= 8) strength++;
    if (/[A-Z]/.test(pwd)) strength++;
    if (/[0-9]/.test(pwd)) strength++;
    if (/[^A-Za-z0-9]/.test(pwd)) strength++;
    return strength;
  };

  const strength = passwordStrength(formData.password);
  const strengthLabels = ["", "Weak", "Fair", "Good", "Strong"];
  const strengthColors = ["", "hsl(0 72% 51%)", "hsl(38 92% 60%)", "hsl(185 80% 60%)", "hsl(152 70% 50%)"];

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!formData.email || !formData.username || !formData.password) {
      toast.error("Please fill in all required fields");
      return;
    }
    if (formData.password.length < 8) {
      toast.error("Password must be at least 8 characters");
      return;
    }

    setIsLoading(true);
    try {
      await registerUser(
        formData.email,
        formData.username,
        formData.password,
        formData.full_name || undefined
      );
      toast.success("Account created! Welcome aboard 🎉");
      router.push("/");
    } catch (err: unknown) {
      const message = err instanceof AxiosError
        ? (err.response?.data as { detail?: string } | undefined)?.detail
        : undefined;
      toast.error(message || "Registration failed");
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center bg-[hsl(222_25%_8%)] relative overflow-hidden py-10">
      {/* Background orbs */}
      <div className="absolute inset-0 overflow-hidden pointer-events-none">
        <div className="absolute -top-40 -right-40 w-96 h-96 rounded-full bg-[hsl(238_66%_58%/0.08)] blur-3xl" />
        <div className="absolute -bottom-40 -left-40 w-96 h-96 rounded-full bg-[hsl(185_80%_60%/0.06)] blur-3xl" />
      </div>

      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative w-full max-w-md mx-4"
      >
        {/* Logo */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center justify-center w-16 h-16 rounded-2xl bg-[hsl(238_66%_58%/0.15)] border border-[hsl(238_66%_58%/0.3)] mb-4 glow-brand">
            <Brain className="w-8 h-8 text-[hsl(238_66%_68%)]" />
          </div>
          <h1 className="text-2xl font-bold gradient-text">Create Account</h1>
          <p className="text-[hsl(215_20%_55%)] mt-1 text-sm">
            Join RAG Research Assistant
          </p>
        </div>

        <div className="glass rounded-2xl p-8">
          <form onSubmit={handleSubmit} className="space-y-4">
            {/* Full Name */}
            <div>
              <label className="block text-sm font-medium text-[hsl(210_40%_80%)] mb-1.5">
                Full name <span className="text-[hsl(215_20%_40%)]">(optional)</span>
              </label>
              <input
                name="full_name"
                type="text"
                value={formData.full_name}
                onChange={handleChange}
                placeholder="Jane Smith"
                className="w-full px-4 py-3 rounded-xl bg-[hsl(222_25%_14%)] border border-[hsl(217_32%_22%)] text-[hsl(210_40%_96%)] placeholder-[hsl(215_20%_40%)] focus:outline-none focus:border-[hsl(238_66%_58%)] focus:ring-2 focus:ring-[hsl(238_66%_58%/0.2)] transition-all"
              />
            </div>

            {/* Username */}
            <div>
              <label className="block text-sm font-medium text-[hsl(210_40%_80%)] mb-1.5">
                Username <span className="text-red-400">*</span>
              </label>
              <input
                name="username"
                type="text"
                value={formData.username}
                onChange={handleChange}
                placeholder="janesmith"
                className="w-full px-4 py-3 rounded-xl bg-[hsl(222_25%_14%)] border border-[hsl(217_32%_22%)] text-[hsl(210_40%_96%)] placeholder-[hsl(215_20%_40%)] focus:outline-none focus:border-[hsl(238_66%_58%)] focus:ring-2 focus:ring-[hsl(238_66%_58%/0.2)] transition-all"
              />
            </div>

            {/* Email */}
            <div>
              <label className="block text-sm font-medium text-[hsl(210_40%_80%)] mb-1.5">
                Email address <span className="text-red-400">*</span>
              </label>
              <input
                name="email"
                type="email"
                value={formData.email}
                onChange={handleChange}
                placeholder="you@example.com"
                className="w-full px-4 py-3 rounded-xl bg-[hsl(222_25%_14%)] border border-[hsl(217_32%_22%)] text-[hsl(210_40%_96%)] placeholder-[hsl(215_20%_40%)] focus:outline-none focus:border-[hsl(238_66%_58%)] focus:ring-2 focus:ring-[hsl(238_66%_58%/0.2)] transition-all"
              />
            </div>

            {/* Password */}
            <div>
              <label className="block text-sm font-medium text-[hsl(210_40%_80%)] mb-1.5">
                Password <span className="text-red-400">*</span>
              </label>
              <div className="relative">
                <input
                  name="password"
                  type={showPassword ? "text" : "password"}
                  value={formData.password}
                  onChange={handleChange}
                  placeholder="Min. 8 characters"
                  className="w-full px-4 py-3 pr-12 rounded-xl bg-[hsl(222_25%_14%)] border border-[hsl(217_32%_22%)] text-[hsl(210_40%_96%)] placeholder-[hsl(215_20%_40%)] focus:outline-none focus:border-[hsl(238_66%_58%)] focus:ring-2 focus:ring-[hsl(238_66%_58%/0.2)] transition-all"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-[hsl(215_20%_45%)] hover:text-[hsl(215_20%_70%)] transition-colors"
                >
                  {showPassword ? <EyeOff className="w-5 h-5" /> : <Eye className="w-5 h-5" />}
                </button>
              </div>

              {/* Password strength indicator */}
              {formData.password && (
                <div className="mt-2">
                  <div className="flex gap-1">
                    {[1, 2, 3, 4].map((level) => (
                      <div
                        key={level}
                        className="h-1 flex-1 rounded-full transition-all duration-300"
                        style={{
                          background: strength >= level ? strengthColors[strength] : "hsl(217 32% 22%)",
                        }}
                      />
                    ))}
                  </div>
                  <p
                    className="text-xs mt-1"
                    style={{ color: strengthColors[strength] }}
                  >
                    {strengthLabels[strength]}
                  </p>
                </div>
              )}
            </div>

            <button
              id="register-submit-btn"
              type="submit"
              disabled={isLoading}
              className="w-full py-3 px-6 rounded-xl font-semibold text-white bg-[hsl(238_66%_58%)] hover:bg-[hsl(238_66%_52%)] disabled:opacity-50 disabled:cursor-not-allowed transition-all duration-200 flex items-center justify-center gap-2 glow-brand mt-2"
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  Creating account…
                </>
              ) : (
                <>
                  <UserPlus className="w-4 h-4" />
                  Create account
                </>
              )}
            </button>
          </form>

          <div className="mt-6 text-center">
            <p className="text-sm text-[hsl(215_20%_45%)]">
              Already have an account?{" "}
              <Link
                href="/login"
                className="text-[hsl(238_66%_68%)] hover:text-[hsl(238_66%_78%)] font-medium transition-colors"
              >
                Sign in
              </Link>
            </p>
          </div>
        </div>
      </motion.div>
    </div>
  );
}

import { useState } from "react";
import { motion } from "framer-motion";
import { Link, useNavigate } from "react-router-dom";
import { 
  TbActivityHeartbeat, 
  TbMail, 
  TbLock, 
  TbUser, 
  TbArrowRight,
  TbLoader2,
  TbCheck
} from "react-icons/tb";
import { useStore } from "@/store/useStore";
import { useTranslation } from "react-i18next";
import axios from "axios";
import { toast } from "sonner";
import { API_BASE } from "@/services/api";

export default function Register() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const [loading, setLoading] = useState(false);
  const [form, setForm] = useState({
    email: "",
    password: "",
    fullName: "",
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await axios.post(`${API_BASE}/v1/auth/register`, {
        email: form.email,
        password: form.password,
        full_name: form.fullName,
        lifestyle_data: {
          age: 32,
          sex: "male",
          bmi: 27,
          sleep: 7,
          activity: 3,
          smoking: false,
          alcohol: false,
          diet: "average"
        }
      });
      toast.success("Account created! Please log in.");
      navigate("/login");
    } catch (err: any) {
      toast.error(err.response?.data?.detail || "Registration failed");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen flex items-center justify-center p-6 bg-[radial-gradient(circle_at_top,_var(--tw-gradient-stops))] from-primary/10 via-background to-background">
      <div className="absolute top-8 left-8">
        <Link to="/" className="flex items-center gap-3 group">
          <div className="h-10 w-10 rounded-xl bg-primary/15 ring-1 ring-primary/40 flex items-center justify-center text-primary text-2xl shadow-[0_0_20px_hsl(var(--primary)/0.4)] group-hover:scale-110 transition-transform">
            <TbActivityHeartbeat />
          </div>
          <span className="text-xl font-bold tracking-tight">digitaltwin <span className="neon-text">health</span></span>
        </Link>
      </div>

      <motion.div 
        initial={{ opacity: 0, scale: 0.95 }}
        animate={{ opacity: 1, scale: 1 }}
        className="w-full max-w-md"
      >
        <div className="glass-card rounded-[32px] p-8 md:p-10 border border-white/5 shadow-2xl">
          <div className="text-center mb-10">
            <h1 className="text-3xl font-black tracking-tight mb-2">Create Account</h1>
            <p className="text-muted-foreground">Start your health simulation today.</p>
          </div>

          <form onSubmit={handleSubmit} className="space-y-5">
            <div className="space-y-2">
              <label className="text-[10px] font-black uppercase tracking-widest text-muted-foreground ml-1">Full Name</label>
              <div className="relative group">
                <TbUser className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <input 
                  type="text" 
                  required
                  placeholder="John Doe"
                  className="w-full h-14 bg-secondary/30 ring-1 ring-white/5 rounded-2xl pl-12 pr-4 text-sm focus:outline-none focus:ring-primary/40 transition-all hover:bg-secondary/40"
                  value={form.fullName}
                  onChange={(e) => setForm({ ...form, fullName: e.target.value })}
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-[10px] font-black uppercase tracking-widest text-muted-foreground ml-1">Email Address</label>
              <div className="relative group">
                <TbMail className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <input 
                  type="email" 
                  required
                  placeholder="john@example.com"
                  className="w-full h-14 bg-secondary/30 ring-1 ring-white/5 rounded-2xl pl-12 pr-4 text-sm focus:outline-none focus:ring-primary/40 transition-all hover:bg-secondary/40"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                />
              </div>
            </div>

            <div className="space-y-2">
              <label className="text-[10px] font-black uppercase tracking-widest text-muted-foreground ml-1">Password</label>
              <div className="relative group">
                <TbLock className="absolute left-4 top-1/2 -translate-y-1/2 text-muted-foreground group-focus-within:text-primary transition-colors" />
                <input 
                  type="password" 
                  required
                  placeholder="••••••••"
                  className="w-full h-14 bg-secondary/30 ring-1 ring-white/5 rounded-2xl pl-12 pr-4 text-sm focus:outline-none focus:ring-primary/40 transition-all hover:bg-secondary/40"
                  value={form.password}
                  onChange={(e) => setForm({ ...form, password: e.target.value })}
                />
              </div>
            </div>

            <div className="flex items-center gap-3 p-4 bg-primary/5 rounded-2xl border border-primary/20 mb-6">
               <TbCheck className="text-primary text-xl flex-shrink-0" />
               <p className="text-[11px] font-medium text-muted-foreground/80 leading-relaxed italic">
                 Your data is encrypted and stored in our MongoDB clinical cloud.
               </p>
            </div>

            <button 
              disabled={loading}
              className="w-full h-14 bg-primary text-primary-foreground font-black text-base rounded-2xl flex items-center justify-center gap-3 hover:scale-[1.02] active:scale-[0.98] transition-all shadow-xl shadow-primary/20 disabled:opacity-70 disabled:hover:scale-100"
            >
              {loading ? <TbLoader2 className="animate-spin text-xl" /> : <>Join the Future <TbArrowRight className="text-xl" /></>}
            </button>
          </form>

          <p className="text-center mt-8 text-sm text-muted-foreground font-medium">
            Already have an account? <Link to="/login" className="text-primary hover:underline ml-1">Log In</Link>
          </p>
        </div>
      </motion.div>
    </div>
  );
}

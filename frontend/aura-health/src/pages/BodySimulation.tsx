import React, { Suspense, useState, useEffect } from "react";
import { Canvas } from "@react-three/fiber";
import { OrbitControls, PerspectiveCamera, Environment, Text, Loader, ContactShadows, Float } from "@react-three/drei";
import { EffectComposer, Bloom } from "@react-three/postprocessing";
import { motion, AnimatePresence } from "framer-motion";
import * as THREE from "three";
import { 
  TbArrowLeft, 
  TbActivity, 
  TbAdjustmentsHorizontal, 
  TbBolt,
  TbAlertCircle,
  TbLoader2
} from "react-icons/tb";
import { useNavigate } from "react-router-dom";
import { useStore } from "@/store/useStore";
import HumanAnatomy from "@/components/BodySimulator/HumanAnatomy";

export default function BodySimulation() {
  const navigate = useNavigate();
  const { 
    lifestyleData, 
    setLifestyle, 
    runSimulation, 
    loading, 
    report, 
    simulationTimeframe, 
    setSimulationTimeframe,
    fetchHealthProjection,
    fetchingProjection
  } = useStore();

  useEffect(() => {
    window.scrollTo(0, 0);
  }, []);

  const timeLabels = ["Now", "6 Months", "1 Year", "2 Years"];

  return (
    <div className="fixed inset-0 bg-[#020617] text-slate-50 flex overflow-hidden font-sans">
      <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,rgba(15,23,42,1)_0%,rgba(2,6,23,1)_100%)]" />
      <div className="absolute inset-0 opacity-10 bg-black/20 pointer-events-none" />

      <header className="absolute top-0 left-0 right-0 z-50 p-6 flex justify-between items-center bg-gradient-to-b from-black/60 to-transparent">
        <button 
          onClick={() => navigate("/dashboard")}
          className="flex items-center gap-2 px-4 py-2 bg-white/5 hover:bg-white/10 rounded-xl border border-white/10 transition-all font-bold backdrop-blur-md"
        >
          <TbArrowLeft className="text-xl" /> Back to Dashboard
        </button>
        <div className="flex flex-col items-center">
          <h1 className="text-xl font-black tracking-tighter uppercase flex items-center gap-2 text-[#00bcd4]">
            <TbActivity className="animate-pulse" /> Digital Twin Heatmap
          </h1>
          <p className="text-[10px] text-[#00bcd4] font-black uppercase tracking-[0.3em] opacity-80">Biological Simulation v0.4.2</p>
        </div>
        <div className="w-32" />
      </header>

      <motion.aside 
        initial={{ x: -100, opacity: 0 }}
        animate={{ x: 0, opacity: 1 }}
        className="relative z-40 w-80 h-full p-8 pt-28 bg-[#020617]/40 backdrop-blur-2xl border-r border-white/5 flex flex-col gap-8 overflow-y-auto"
      >
        <div>
          <h2 className="text-xs font-black uppercase tracking-widest text-primary mb-6 flex items-center gap-2">
            <TbAdjustmentsHorizontal /> Lifestyle Parameters
          </h2>
          
          <div className="space-y-8">
            <div className="space-y-3">
              <div className="flex justify-between text-xs font-bold text-slate-400">
                <span>Body Mass Index (BMI)</span>
                <span className="text-primary">{lifestyleData.bmi.toFixed(1)}</span>
              </div>
              <input type="range" min="15" max="45" step="0.1" value={lifestyleData.bmi} onChange={(e) => setLifestyle("bmi", parseFloat(e.target.value))} className="w-full h-1.5 bg-white/10 rounded-lg appearance-none cursor-pointer accent-primary" />
            </div>

            <div className="space-y-3">
              <div className="flex justify-between text-xs font-bold text-slate-400">
                <span>Sleep Hours</span>
                <span className="text-primary">{lifestyleData.sleep}h</span>
              </div>
              <input type="range" min="3" max="10" step="0.5" value={lifestyleData.sleep} onChange={(e) => setLifestyle("sleep", parseFloat(e.target.value))} className="w-full h-1.5 bg-white/10 rounded-lg appearance-none cursor-pointer accent-primary" />
            </div>

            <div className="space-y-3">
              <div className="flex justify-between text-xs font-bold text-slate-400">
                <span>Activity (0-5)</span>
                <span className="text-primary">{lifestyleData.activity}</span>
              </div>
              <input type="range" min="0" max="5" step="1" value={lifestyleData.activity} onChange={(e) => setLifestyle("activity", parseInt(e.target.value))} className="w-full h-1.5 bg-white/10 rounded-lg appearance-none cursor-pointer accent-primary" />
            </div>

             <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl border border-white/5">
                <span className="text-xs font-bold">Alcohol Units</span>
                <button onClick={() => setLifestyle("alcohol", !lifestyleData.alcohol)} className={`w-10 h-5 rounded-full transition-colors relative ${lifestyleData.alcohol ? 'bg-primary' : 'bg-slate-700'}`}>
                  <div className={`absolute top-1 w-3 h-3 bg-white rounded-full transition-all ${lifestyleData.alcohol ? 'left-6' : 'left-1'}`} />
                </button>
             </div>

             <div className="flex items-center justify-between p-4 bg-white/5 rounded-xl border border-white/5">
                <span className="text-xs font-bold">Smoking</span>
                <button onClick={() => setLifestyle("smoking", !lifestyleData.smoking)} className={`w-10 h-5 rounded-full transition-colors relative ${lifestyleData.smoking ? 'bg-primary' : 'bg-slate-700'}`}>
                  <div className={`absolute top-1 w-3 h-3 bg-white rounded-full transition-all ${lifestyleData.smoking ? 'left-6' : 'left-1'}`} />
                </button>
             </div>
          </div>
        </div>

        <button 
          onClick={() => runSimulation()}
          disabled={loading}
          className="w-full py-4 bg-primary text-primary-foreground font-black rounded-xl shadow-[0_0_20px_rgba(var(--primary-rgb),0.3)] hover:brightness-110 active:scale-95 transition-all flex items-center justify-center gap-2 uppercase tracking-tighter"
        >
          {loading ? <TbLoader2 className="animate-spin text-xl" /> : <TbBolt className="text-xl" />}
          Run Live Simulation
        </button>
      </motion.aside>

      <main className="flex-1 relative">
        <Suspense fallback={<div className="absolute inset-0 flex flex-col items-center justify-center z-50 animate-pulse"><TbLoader2 className="text-6xl text-primary animate-spin mb-4" /><p className="font-black text-primary tracking-widest uppercase">Initializing Digital Twin...</p></div>}>
          <Canvas 
            className="w-full h-full"
            gl={{ antialias: true, toneMapping: THREE.ACESFilmicToneMapping, toneMappingExposure: 1.6 }}
          >
            <PerspectiveCamera makeDefault position={[0, 0, 5]} fov={45} />
            <OrbitControls enablePan={true} minDistance={1} maxDistance={15} makeDefault />
            
            <Environment preset="city" intensity={1.5} />
            <ambientLight intensity={1.2} />
            <directionalLight position={[5, 5, 5]} intensity={5} color="#ffffff" castShadow />
            <directionalLight position={[-5, 5, -5]} intensity={6} color="#00bcd4" />
            <spotLight position={[0, 10, 0]} intensity={4} angle={0.6} penumbra={1} />
            
            <Float speed={1.5} rotationIntensity={0.2} floatIntensity={0.5}>
                <HumanAnatomy />
            </Float>
            
            <ContactShadows position={[0, -2, 0]} opacity={0.4} scale={10} blur={24} far={4} color="#000" />
            

          </Canvas>
        </Suspense>

        <div className="absolute bottom-10 left-1/2 -translate-x-1/2 z-40 w-full max-w-xl px-4">
           <div className="glass-card p-6 rounded-3xl backdrop-blur-3xl border border-white/10 shadow-2xl">
              <div className="flex justify-between mb-4">
                 {timeLabels.map((label, idx) => (
                    <button key={label} onClick={() => { setSimulationTimeframe(idx); if (idx > 0) fetchHealthProjection(); }} className={`text-[10px] font-black uppercase tracking-widest transition-all ${simulationTimeframe === idx ? "text-primary scale-110" : "text-slate-500 hover:text-white"}`}>
                      {label}
                    </button>
                 ))}
              </div>
              <div className="relative h-2 bg-white/5 rounded-full">
                 <motion.div animate={{ left: `${(simulationTimeframe / 3) * 100}%` }} className="absolute top-0 w-1/4 h-full bg-primary rounded-full shadow-[0_0_15px_rgba(var(--primary-rgb),0.5)] transition-all" />
              </div>
           </div>
        </div>
      </main>

      <motion.aside 
        initial={{ x: 100, opacity: 0 }}
        animate={{ x: 0, opacity: 1 }}
        className="relative z-40 w-96 h-full p-8 pt-28 bg-[#020617]/40 backdrop-blur-2xl border-l border-white/5 overflow-y-auto"
      >
        <h2 className="text-xs font-black uppercase tracking-widest text-primary mb-6 flex items-center gap-2">
          <TbActivity /> Biological Diagnostics
        </h2>

        <div className="flex flex-col gap-6">
          <AnimatePresence mode="wait">
            {!report ? (
              <motion.div key="empty" initial={{ opacity: 0 }} animate={{ opacity: 1 }} className="py-20 text-center text-slate-500 italic text-sm">
                No simulation data active. Increase BMI or decrease sleep to see physiological impacts.
              </motion.div>
            ) : (
              <motion.div key="summary" initial={{ opacity: 0, scale: 0.95 }} animate={{ opacity: 1, scale: 1 }} className="space-y-6">
                <div className="p-6 rounded-2xl bg-white/5 border border-white/10 shadow-inner">
                  <p className="text-sm leading-relaxed text-slate-300">{report.summary}</p>
                </div>
                <div className="grid grid-cols-1 gap-4">
                  {Object.entries(report.organ_insights).map(([name, data]) => {
                    const risk = data.numerical_score;
                    return (
                      <div key={name} className="p-4 rounded-xl bg-white/5 border border-white/5 flex flex-col gap-2">
                        <div className="flex justify-between items-center">
                          <span className="text-[10px] font-black uppercase tracking-widest text-slate-400">{name}</span>
                          <span className={`text-[10px] font-black uppercase px-2 py-0.5 rounded ${risk > 60 ? "bg-red-500/20 text-red-400" : risk > 30 ? "bg-yellow-500/20 text-yellow-400" : "bg-green-500/20 text-green-400"}`}>
                            {data.risk_label}
                          </span>
                        </div>
                        <div className="text-xs font-medium text-slate-300">{data.explanation}</div>
                      </div>
                    );
                  })}
                </div>
                <div className="p-6 rounded-2xl bg-primary/10 border border-primary/20">
                   <h4 className="text-[10px] font-black uppercase text-primary mb-2">Causal Narrative</h4>
                   <p className="text-xs italic text-primary/80 leading-relaxed font-medium">{report.causal_narrative}</p>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </motion.aside>

      <Loader />
    </div>
  );
}

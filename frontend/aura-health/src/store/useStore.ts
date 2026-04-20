import { create } from "zustand";
import { fetchHealthReport, API_BASE } from "@/services/api";
import i18n from "i18next";

export type RiskLevel = "low" | "moderate" | "high" | "critical" | "healthy";
export type DietType = "balanced" | "average" | "poor";

export interface LifestyleData {
  age: number;
  sex: "male" | "female";
  bmi: number;
  sleep: number;
  activity: number;
  smoking: boolean;
  alcohol: boolean;
  diet: DietType;
}

export interface OrganScore {
  numerical_score: number;
  risk_label: RiskLevel;
  top_factor: string;
  explanation: string;
  recommendation: string;
}

export interface OrganInsights {
  heart: OrganScore;
  lungs: OrganScore;
  liver: OrganScore;
  kidneys: OrganScore;
  brain: OrganScore;
}

export interface HealthReport {
  summary: string;
  risk_level: RiskLevel;
  organ_insights: OrganInsights;
  causal_narrative: string;
  priority_actions: string[];
  what_if_insight: string;
  feedback_integration: string;
  disclaimer: string;
  language_note: string;
}
  
export interface ReportAnalysis {
  summary: string;
  key_findings: string[];
  organ_impacts: Record<string, string>;
  recommendations: string[];
  language: string;
}

export interface Doctor {
  hospital_name: string;
  doctor_type: string;
  tier: string;
  rating: number;
  userRatingCount: number;
  address: string;
  phone: string;
  maps_url: string;
}

export interface TrendPoint {
  month: string;
  heart: number;
  lungs: number;
  liver: number;
  kidneys: number;
  brain: number;
}

export interface CareGuidanceData {
  immediate_care_steps: string[];
  dos_and_donts: string[];
  warning_signs: string[];
  supportive_note: string;
  safety_disclaimer: string;
}

export interface HealthProjectionResponse {
  projection: Record<string, number[]>;
  note: string;
}

interface StoreState {
  lifestyleData: LifestyleData;
  report: HealthReport | null;
  loading: boolean;
  user: any | null;
  hoveredOrgan: keyof OrganInsights | null;
  setLifestyle: <K extends keyof LifestyleData>(k: K, v: LifestyleData[K]) => void;
  setLifestyleBatch: (data: Partial<LifestyleData>) => void;
  setHoveredOrgan: (o: keyof OrganInsights | null) => void;
  runSimulation: () => Promise<void>;
  setUser: (user: any) => void;
  initializeAuth: () => Promise<void>;
  logout: () => void;
  reportAnalysisData: ReportAnalysis | null;
  analyzing: boolean;
  analyzerError: string | null;
  analyzerStatus: string | null;
  analyzeReport: (file: File, language: string) => Promise<void>;
  recommendedDoctors: Doctor[];
  fetchingDoctors: boolean;
  doctorError: string | null;
  userCity: string;
  setCity: (city: string) => void;
  fetchDoctors: (specialist: string, city: string, risk_level: string) => Promise<void>;
  careGuidanceData: CareGuidanceData | null;
  fetchingGuidance: boolean;
  guidanceError: string | null;
  fetchGuidance: () => Promise<void>;
  careChatData: CareGuidanceData | null;
  sendingChat: boolean;
  chatError: string | null;
  sendCareChatMessage: (query: string) => Promise<void>;
  resetCareChat: () => void;
  projectionData: HealthProjectionResponse | null;
  fetchingProjection: boolean;
  projectionError: string | null;
  fetchHealthProjection: () => Promise<void>;
  simulationTimeframe: number; // 0, 1, 2, 3 (Now, 6M, 1Y, 2Y)
  setSimulationTimeframe: (idx: number) => void;
  getOrganRisk: (organ: keyof OrganInsights) => number;
}

export const useStore = create<StoreState>((set, get) => ({
  lifestyleData: {
    age: 32,
    sex: "male",
    bmi: 27,
    sleep: 5.5,
    activity: 2,
    smoking: true,
    alcohol: true,
    diet: "average",
  },
  projectionData: null,
  fetchingProjection: false,
  projectionError: null,
  simulationTimeframe: 0,
  setSimulationTimeframe: (idx) => set({ simulationTimeframe: idx }),
  getOrganRisk: (organ) => {
    const s = get();
    if (s.simulationTimeframe === 0) {
      return s.report?.organ_insights[organ]?.numerical_score || 0;
    }
    if (s.projectionData && s.projectionData.projection[organ]) {
      return s.projectionData.projection[organ][s.simulationTimeframe] || 0;
    }
    return s.report?.organ_insights[organ]?.numerical_score || 0;
  },
  report: null,
  loading: false,
  user: null,
  hoveredOrgan: null,
  setLifestyle: (k, v) =>
    set((s) => ({ lifestyleData: { ...s.lifestyleData, [k]: v } })),
  setLifestyleBatch: (data) =>
    set((s) => ({ lifestyleData: { ...s.lifestyleData, ...data } })),
  setHoveredOrgan: (o) => set({ hoveredOrgan: o }),
  logout: () => {
    localStorage.removeItem("twin_token");
    set({
      user: null,
      report: null,
      projectionData: null,
      projectionError: null,
      fetchingProjection: false,
    });
  },
  setUser: (user) => set({ user }),
  initializeAuth: async () => {
    const token = localStorage.getItem("twin_token");
    if (!token) return;
    try {
      const { fetchCurrentUser } = await import("@/services/api");
      const user = await fetchCurrentUser();
      set({ 
        user,
        lifestyleData: { ...get().lifestyleData, ...user.lifestyle_data }
      });
    } catch (e) {
      console.error("Auth initialization failed:", e);
      localStorage.removeItem("twin_token");
      set({ user: null });
    }
  },
  runSimulation: async () => {
    set({ loading: true });
    try {
      const report = await fetchHealthReport(get().lifestyleData, i18n.language);
      set({
        report,
        loading: false,
        projectionData: null,
        projectionError: null,
      });
      if (report && report.organ_insights) {
        let highestOrgan = "heart";
        let maxRisk = 0;
        Object.entries(report.organ_insights).forEach(([organ, data]) => {
          const score = (data as OrganScore).numerical_score;
          if (score > maxRisk) {
            maxRisk = score;
            highestOrgan = organ;
          }
        });
        const specialistMap: Record<string, string> = {
          "heart": "cardiologist",
          "lungs": "pulmonologist",
          "liver": "gastroenterologist",
          "kidneys": "nephrologist",
          "brain": "neurologist"
        };
        const specialist = specialistMap[highestOrgan as keyof typeof specialistMap] || "general physician";
        get().fetchDoctors(specialist, get().userCity, report.risk_level);
      }
    } catch (e) {
      console.error("Simulation Error:", e);
      set({ loading: false });
    }
  },
  reportAnalysisData: null,
  analyzing: false,
  analyzerError: null,
  analyzerStatus: null,
  analyzeReport: async (file, language) => {
    set({ analyzing: true, analyzerError: null, analyzerStatus: "Initiating analysis protocol..." });
    try {
      const axios = (await import("axios")).default;
      const formData = new FormData();
      formData.append("file", file);
      formData.append("language", language);
      
      const baseUrl = API_BASE;
        
      set({ analyzerStatus: "Extracting clinical biological markers..." });
      
      const res = await axios.post(`${baseUrl}/v1/ingest-pdf`, formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });
      
      set({ analyzerStatus: "Correlating lab data with Digital Twin..." });
      
      set({ 
        reportAnalysisData: res.data,
        analyzing: false,
        analyzerStatus: null
      });
      
      if (res.data.primary_specialist_needed) {
        get().fetchDoctors(res.data.primary_specialist_needed, get().userCity, res.data.risk_level || "moderate");
      }
    } catch (e: any) {
      console.error("Analysis Error:", e);
      set({ 
        analyzerError: e.response?.data?.detail || "System connection timeout. Please verify backend state.",
        analyzing: false,
        analyzerStatus: null
      });
    }
  },
  recommendedDoctors: [],
  fetchingDoctors: false,
  doctorError: null,
  userCity: "Hyderabad",
  setCity: (city: string) => set({ userCity: city }),
  fetchDoctors: async (specialist, city, risk_level) => {
    set({ fetchingDoctors: true, doctorError: null });
    try {
      const axios = (await import("axios")).default;
      const res = await axios.get(`${API_BASE}/v1/doctors`, {
        params: { specialist, location: city, risk_level }
      });
      set({ recommendedDoctors: res.data, fetchingDoctors: false });
    } catch (e: any) {
      console.error("Error fetching doctors:", e);
      set({ doctorError: e.response?.data?.detail || "Provider lookup failed", fetchingDoctors: false });
    }
  },
  careGuidanceData: null,
  fetchingGuidance: false,
  guidanceError: null,
  fetchGuidance: async () => {
    set({ fetchingGuidance: true, guidanceError: null });
    try {
      const axios = (await import("axios")).default;
      const s = get();
      const payload = {
        user_profile: s.user || { age: s.lifestyleData.age },
        organ_scores: s.report?.organ_insights || null,
        symptoms: []
      };
      const res = await axios.post(`${API_BASE}/v1/care-guidance`, payload);
      set({ careGuidanceData: res.data, fetchingGuidance: false });
    } catch (e: any) {
      console.error("Error fetching care guidance:", e);
      set({ guidanceError: e.response?.data?.detail || "Guidance failed", fetchingGuidance: false });
    }
  },
  careChatData: null,
  sendingChat: false,
  chatError: null,
  resetCareChat: () => set({ careChatData: null, chatError: null }),
  sendCareChatMessage: async (query: string) => {
    set({ sendingChat: true, chatError: null });
    try {
      const axios = (await import("axios")).default;
      const res = await axios.post(`${API_BASE}/v1/care-chat`, { query });
      set({ careChatData: res.data, sendingChat: false });
    } catch (e: any) {
      console.error("Error sending care chat:", e);
      set({ chatError: e.response?.data?.detail || "Submission failed", sendingChat: false });
    }
  },
  fetchHealthProjection: async () => {
    const { lifestyleData, report } = get();
    if (!report?.organ_insights) {
      set({
        projectionError:
          "Run a health simulation from the Insights tab first so organ scores are available.",
      });
      return;
    }
    set({ fetchingProjection: true, projectionError: null });
    const scores: Record<string, any> = {};
    Object.entries(report.organ_insights).forEach(([organ, data]) => {
      scores[organ] = { score: (data as OrganScore).numerical_score };
    });
    try {
      const axios = (await import("axios")).default;
      const res = await axios.post<HealthProjectionResponse>(`${API_BASE}/v1/health-projection`, {
        user_profile: {
          age: lifestyleData.age,
          sex: "male",
          bmi: lifestyleData.bmi,
          sleep_hours: lifestyleData.sleep,
          activity_level: lifestyleData.activity,
          diet_type: lifestyleData.diet,
          smoker: lifestyleData.smoking,
          alcohol_units_per_week: lifestyleData.alcohol ? 10 : 0
        },
        organ_scores: scores
      }, { timeout: 40000 });
      set({ projectionData: res.data, fetchingProjection: false });
    } catch (error: any) {
      console.error("Projection Error:", error);
      set({ projectionError: error.response?.data?.detail || "Projection failed", fetchingProjection: false });
    }
  }
}));

import React, { useEffect, useState, useRef } from 'react';
import { dashboardAPI, plannerAPI, trackerAPI, profileAPI } from '../services/api';
import { DashboardData, MealPlan, Meal, MealLog, MedicalHistory } from '../types';
import { 
  Flame, Droplet, CheckCircle2, UserCheck, Eye, Mic, MicOff,
  Volume2, VolumeX, AlertTriangle, RefreshCw, Plus, Minus, Download
} from 'lucide-react';
import { 
  BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, 
  LineChart, Line, CartesianGrid 
} from 'recharts';
import { formatApiError } from '../utils/apiError';
import { parseExtraFoodInput } from '../utils/extraFood';
import { readUiMode, UI_MODE_EVENT, UiMode } from '../utils/uiMode';

interface DashboardProps {
}

const MEDICAL_LABELS: Array<{ key: keyof Omit<MedicalHistory, 'others'>; label: string }> = [
  { key: 'diabetes', label: 'Diabetes' },
  { key: 'hypertension', label: 'Hypertension' },
  { key: 'heart_disease', label: 'Heart disease' },
  { key: 'kidney_disease', label: 'Kidney disease' },
  { key: 'liver_disease', label: 'Liver disease' },
  { key: 'thyroid', label: 'Thyroid' },
  { key: 'cholesterol', label: 'Cholesterol' },
  { key: 'arthritis', label: 'Arthritis' },
  { key: 'osteoporosis', label: 'Osteoporosis' },
  { key: 'digestive_disorders', label: 'Digestive disorders' },
];

export const Dashboard: React.FC<DashboardProps> = () => {
  const [stats, setStats] = useState<DashboardData | null>(null);
  const [plan, setPlan] = useState<MealPlan | null>(null);
  const [logs, setLogs] = useState<MealLog[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [caregiverMode, setCaregiverMode] = useState(false);
  const [chartRange, setChartRange] = useState<'week' | 'month'>('week');
  const [uiMode, setUiMode] = useState<UiMode>(readUiMode());
  const [loadError, setLoadError] = useState('');
  const [actionError, setActionError] = useState('');
  
  const [activeVoiceField, setActiveVoiceField] = useState<string | null>(null);
  const [extraFoodInputs, setExtraFoodInputs] = useState<Record<string, string>>({});
  const [listening, setListening] = useState(false);
  const recognitionRef = useRef<any>(null);
  
  const [speakingMeal, setSpeakingMeal] = useState<string | null>(null);

  const mealLogs = logs.filter(log => log.meal_category !== 'WATER_TRACKER');

  const fetchDashboardData = async () => {
    const errors: string[] = [];
    try {
      const statsData = await dashboardAPI.getStats();
      setStats(statsData);
    } catch (err) {
      errors.push(formatApiError(err, 'Could not load dashboard stats.'));
    }
    try {
      const planData = await plannerAPI.getPlan();
      setPlan(planData);
    } catch (err) {
      errors.push(formatApiError(err, 'Could not load the meal plan.'));
    }
    try {
      const logsData = await trackerAPI.getLogs();
      setLogs(logsData.filter(log => log.meal_category !== 'WATER_TRACKER'));
    } catch (err) {
      errors.push(formatApiError(err, 'Could not load meal logs.'));
    } finally {
      setLoadError(errors.join(' '));
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboardData();
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
      }
    };
  }, []);

  useEffect(() => {
    const onModeChange = (event: Event) => {
      const next = (event as CustomEvent<UiMode>).detail;
      if (next === 'normal' || next === 'elder') {
        setUiMode(next);
      }
    };
    window.addEventListener(UI_MODE_EVENT, onModeChange);
    return () => window.removeEventListener(UI_MODE_EVENT, onModeChange);
  }, []);

  const regenerateAndRefresh = async (fallbackMessage: string) => {
    try {
      const regenerated = await plannerAPI.regeneratePlan();
      setPlan(regenerated);
    } catch (err) {
      setActionError(formatApiError(err, fallbackMessage));
    }
    await fetchDashboardData();
  };

  const handleRefreshPlan = async () => {
    setRefreshing(true);
    setActionError('');
    try {
      const regenerated = await plannerAPI.regeneratePlan();
      setPlan(regenerated);
      await fetchDashboardData();
    } catch (err) {
      setActionError(formatApiError(err, 'Could not re-calculate the meal plan. Please try again.'));
    } finally {
      setRefreshing(false);
    }
  };

  const handleWaterUpdate = async (amount: number) => {
    const currentWater = stats?.water_intake_ml ?? 0;
    if (amount < 0 && currentWater <= 0) {
      return;
    }
    if (amount < 0 && currentWater + amount < 0) {
      return;
    }

    setActionError('');
    try {
      await trackerAPI.logWater(amount);
      await fetchDashboardData();
    } catch (err) {
      setActionError(formatApiError(err, 'Could not update water intake. Please try again.'));
    }
  };

  const handleLogMeal = async (category: string, status: 'FULL' | 'HALF' | 'SKIPPED') => {
    setActionError('');
    try {
      await trackerAPI.logMeal(category, status);
      if (status === 'SKIPPED' || status === 'HALF') {
        await regenerateAndRefresh('Meal was logged, but the plan could not be updated. Please tap Re-Calculate Plan.');
      } else {
        await fetchDashboardData();
      }
    } catch (err) {
      setActionError(formatApiError(err, 'Could not log this meal. Please try again.'));
    }
  };

  const handleLogExtraFood = async (category: string) => {
    const input = extraFoodInputs[category] || '';
    if (!input.trim()) return;

    const existingLog = mealLogs.find(l => l.meal_category === category);
    if (!existingLog) {
      setActionError('Please tap SKIPPED, HALF, or FULL for this meal before saving extra food.');
      return;
    }

    setActionError('');
    try {
      const parsed = parseExtraFoodInput(input);
      const currentExtras = existingLog.extra_foods_consumed || [];
      const updatedExtras = [...currentExtras, parsed];
      
      await trackerAPI.logMeal(category, existingLog.status, updatedExtras);
      setExtraFoodInputs(prev => ({ ...prev, [category]: '' }));
      await regenerateAndRefresh('Extra food was saved, but the plan could not be updated. Please tap Re-Calculate Plan.');
    } catch (err) {
      setActionError(formatApiError(err, 'Could not save extra food. Please try again.'));
    }
  };

  const startSpeechRecognition = (category: string) => {
    if (listening && activeVoiceField === category) {
      if (recognitionRef.current) {
        recognitionRef.current.stop();
      }
      setListening(false);
      setActiveVoiceField(null);
      return;
    }

    if (recognitionRef.current) {
      recognitionRef.current.abort();
    }

    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert("Voice input (Speech Recognition) is not supported on this browser or connection. Note: Chrome/Safari are recommended, and a secure connection (HTTPS or localhost) is required.");
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = 'en-IN';
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;
      recognitionRef.current = recognition;

      recognition.onstart = () => {
        setListening(true);
        setActiveVoiceField(category);
      };

      recognition.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        setExtraFoodInputs(prev => ({
          ...prev,
          [category]: ((prev[category] || '').trim() + ' ' + transcript).trim()
        }));
      };

      recognition.onerror = (event: any) => {
        console.error("Speech recognition error:", event.error);
        if (event.error === 'not-allowed') {
          alert("Microphone permission was denied. Please allow microphone access in your browser settings to use voice dictation.");
        } else if (event.error === 'no-speech') {
          // Silently handle no-speech
        } else if (event.error === 'aborted') {
          // Silently handle manual abort
        } else {
          alert(`Speech recognition error: ${event.error}`);
        }
        setListening(false);
        setActiveVoiceField(null);
      };

      recognition.onend = () => {
        setListening(false);
        setActiveVoiceField(null);
        recognitionRef.current = null;
      };

      recognition.start();
    } catch (e: any) {
      console.error("Failed to start speech recognition:", e);
      alert(`Failed to start speech recognition: ${e.message || e}`);
      setListening(false);
      setActiveVoiceField(null);
    }
  };

  const speakMealAloud = (meal: Meal) => {
    if ('speechSynthesis' in window) {
      if (speakingMeal === meal.category) {
        window.speechSynthesis.cancel();
        setSpeakingMeal(null);
        return;
      }
      
      window.speechSynthesis.cancel();
      const itemsList = meal.food_items.map(item => `${item.quantity} of ${item.name}`).join(', ');
      const textToSpeak = `For ${meal.category.toLowerCase().replace('_', ' ')}, the dietician recommends: ${itemsList}. Reason: ${meal.selection_reason}`;
      
      const utterance = new SpeechSynthesisUtterance(textToSpeak);
      utterance.rate = 0.9;
      
      utterance.onend = () => setSpeakingMeal(null);
      utterance.onerror = () => setSpeakingMeal(null);
      
      setSpeakingMeal(meal.category);
      window.speechSynthesis.speak(utterance);
    } else {
      alert("Text-to-speech is not supported on this browser.");
    }
  };

  const handleExportReport = async () => {
    if (!plan || !stats) return;

    setActionError('');
    try {
      const [profile, medical, allergies, preferences] = await Promise.all([
        profileAPI.getProfile(),
        profileAPI.getMedicalHistory(),
        profileAPI.getAllergies(),
        profileAPI.getPreferences(),
      ]);

      const conditions = MEDICAL_LABELS
        .filter(item => medical[item.key])
        .map(item => item.label);
      if (medical.others?.trim()) {
        conditions.push(medical.others.trim());
      }
    
      let content = `NUTRIMIND AI - GERIATRIC CLINICAL REPORT\n`;
      content += `Date: ${plan.date}\n`;
      content += `Patient: ${profile.name}\n`;
      content += `Age: ${profile.age} | Gender: ${profile.gender}\n`;
      content += `Patient BMI: ${stats.bmi} (${stats.bmi_status})\n`;
      content += `Total Calories Logged: ${stats.calories_today} kcal / Target: ${stats.daily_nutrition.target_calories} kcal\n`;
      content += `Total Protein Logged: ${stats.protein_today} g / Target: ${stats.daily_nutrition.target_protein} g\n`;
      content += `Water Consumption: ${stats.water_intake_ml} ml / Goal: 2000 ml\n\n`;

      content += `--- MEDICAL CONDITIONS ---\n`;
      content += conditions.length > 0 ? `${conditions.join(', ')}\n\n` : `None recorded\n\n`;

      content += `--- ALLERGIES ---\n`;
      content += allergies.length > 0 ? `${allergies.join(', ')}\n\n` : `None recorded\n\n`;

      content += `--- FOOD PREFERENCES ---\n`;
      content += `Likes: ${preferences.likes.length > 0 ? preferences.likes.join(', ') : 'None recorded'}\n`;
      content += `Dislikes: ${preferences.dislikes.length > 0 ? preferences.dislikes.join(', ') : 'None recorded'}\n\n`;
      
      content += `--- MEAL PLAN DETAILS ---\n`;
      plan.meals.forEach(m => {
        const log = mealLogs.find(l => l.meal_category === m.category);
        content += `[${m.category}] Status: ${log?.status || 'NOT LOGGED'}\n`;
        m.food_items.forEach(item => {
          content += `- ${item.name} (${item.quantity})\n`;
        });
        if (log?.extra_foods_consumed && log.extra_foods_consumed.length > 0) {
          content += `Extra foods:\n`;
          log.extra_foods_consumed.forEach(extra => {
            content += `- ${extra.name} (${extra.quantity})\n`;
          });
        }
        content += `Reason: ${m.selection_reason}\n\n`;
      });

      content += `--- MEAL LOGS ---\n`;
      if (mealLogs.length === 0) {
        content += `No meals logged for today.\n\n`;
      } else {
        mealLogs.forEach(log => {
          content += `[${log.meal_category}] ${log.status}`;
          if (log.extra_foods_consumed && log.extra_foods_consumed.length > 0) {
            content += ` | Extra: ${log.extra_foods_consumed.map(extra => `${extra.name} (${extra.quantity})`).join(', ')}`;
          }
          content += `\n`;
        });
        content += `\n`;
      }
      
      if (stats.warnings.length > 0) {
        content += `--- SAFETY ALERTS & WARNINGS ---\n`;
        stats.warnings.forEach(w => {
          content += `⚠️ ${w}\n`;
        });
      }

      const blob = new Blob([content], { type: 'text/plain;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `NutriMind_Geriatric_Report_${plan.date}.txt`;
      link.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setActionError(formatApiError(err, 'Could not export the caregiver report. Please try again.'));
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-slate-100">
        <div className="w-12 h-12 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-elderly-base font-medium">Analyzing RAG database & generating your clinical plan...</p>
      </div>
    );
  }

  if (!stats || !plan) {
    return (
      <div className="pb-20">
        <main className="max-w-3xl mx-auto px-6 py-16">
          <div className="glass-panel p-8 rounded-3xl text-center space-y-5">
            <p className="text-elderly-lg font-semibold text-rose-200">
              {loadError || 'Could not load your dashboard stats or meal plan. Please try again.'}
            </p>
            <button
              type="button"
              onClick={() => {
                setLoading(true);
                fetchDashboardData();
              }}
              className="py-3 px-8 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 text-slate-950 font-bold text-elderly-base"
            >
              Retry
            </button>
          </div>
        </main>
      </div>
    );
  }

  const waterChartData = stats
    ? chartRange === 'week'
      ? Object.keys(stats.weekly_water || {}).map(day => ({ name: day, amount: stats.weekly_water[day] }))
      : Object.keys(stats.monthly_water || {}).map(day => ({ name: day.slice(5), amount: stats.monthly_water[day] }))
    : [];
  
  const completionChartData = stats
    ? chartRange === 'week'
      ? Object.keys(stats.weekly_completion || {}).map(day => ({ name: day, rate: stats.weekly_completion[day] }))
      : Object.keys(stats.monthly_completion || {}).map(day => ({ name: day.slice(5), rate: stats.monthly_completion[day] }))
    : [];

  const calorieChartData = stats
    ? Object.keys(stats.monthly_calories || {}).map(day => ({ name: day.slice(5), calories: stats.monthly_calories[day] }))
    : [];

  const displayedWater = Math.max(0, stats?.water_intake_ml ?? 0);
  const chartTickSize = uiMode === 'elder' ? 16 : 12;
  const monthTickSize = uiMode === 'elder' ? 12 : 11;

  return (
    <div className="pb-20">
      <main className="max-w-7xl mx-auto px-6 py-8">
        
        <div className="flex flex-col sm:flex-row justify-between items-start sm:items-center gap-4 mb-8 pb-6 border-b border-slate-850">
          <div>
            <h1 className="text-3xl font-extrabold text-slate-100 tracking-tight">
              Geriatric Health Dashboard
            </h1>
            <p className="text-slate-400 text-elderly-base mt-1">
              Welcome back to your personalized diet tracker and wellness portal.
            </p>
          </div>
          <div className="flex items-center gap-4 shrink-0">
            <button
              onClick={() => setCaregiverMode(!caregiverMode)}
              className={`py-3 px-5 rounded-xl border font-bold flex items-center gap-2 text-elderly-base transition-all cursor-pointer min-h-[48px] ${
                caregiverMode 
                  ? 'bg-indigo-600/30 border-indigo-500 text-indigo-200 shadow-md shadow-indigo-600/5' 
                  : 'bg-slate-900 border-slate-700 text-slate-300 hover:bg-slate-850'
              }`}
            >
              <Eye className="w-5 h-5" />
              {caregiverMode ? 'Exit Caregiver Mode' : 'Caregiver Mode'}
            </button>
          </div>
        </div>

        {(loadError || actionError) && (
          <div className="mb-8 p-4 rounded-2xl bg-rose-500/10 border border-rose-500/20 text-rose-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <p className="text-elderly-base font-semibold">{loadError || actionError}</p>
            {loadError && (
              <button
                type="button"
                onClick={() => {
                  setLoading(true);
                  fetchDashboardData();
                }}
                className="py-3 px-5 rounded-xl bg-rose-500 text-white font-bold text-elderly-base shrink-0"
              >
                Retry
              </button>
            )}
          </div>
        )}
        
        {stats?.warnings && stats.warnings.length > 0 && (
          <div className="mb-8 space-y-3">
            {stats.warnings.map((warn, idx) => (
              <div key={idx} className="p-4 rounded-2xl bg-amber-500/10 border border-amber-500/20 text-amber-300 flex items-start gap-3 shadow-md">
                <AlertTriangle className="w-6 h-6 text-amber-500 shrink-0 mt-0.5" />
                <p className="text-elderly-lg font-semibold">{warn}</p>
              </div>
            ))}
          </div>
        )}

        <section className="grid grid-cols-1 md:grid-cols-4 gap-6 mb-10">
          
          <div className="glass-panel p-6 rounded-3xl shadow-xl flex items-center justify-between border-l-8 border-emerald-500">
            <div>
              <p className="text-slate-400 text-elderly-base font-medium">Body Mass Index (BMI)</p>
              <h3 className="text-3xl font-extrabold text-slate-100 mt-1">
                {stats?.bmi != null ? Number(stats.bmi).toFixed(1) : '—'}
              </h3>
              <span className="text-elderly-base bg-emerald-500/10 text-emerald-300 px-2 py-0.5 rounded-full font-bold mt-2 inline-block">
                {stats?.bmi_status || 'Not available'}
              </span>
            </div>
            <UserCheck className="w-12 h-12 text-emerald-500 opacity-80" />
          </div>

          <div className="glass-panel p-6 rounded-3xl shadow-xl flex flex-col justify-between border-l-8 border-amber-500">
            <div className="flex items-center justify-between mb-2">
              <div>
                <p className="text-slate-400 text-elderly-base font-medium">Calories Today</p>
                <h3 className="text-3xl font-extrabold text-slate-100 mt-1">{stats?.calories_today} kcal</h3>
              </div>
              <Flame className="w-10 h-10 text-amber-500 opacity-80" />
            </div>
            <div>
              <div className="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden">
                <div 
                  className="bg-amber-500 h-full rounded-full transition-all duration-500" 
                  style={{ width: `${Math.min(((stats?.calories_today || 0) / (stats?.daily_nutrition.target_calories || 2000)) * 100, 100)}%` }}
                />
              </div>
              <p className="text-elderly-base text-slate-400 mt-1.5 font-medium">Goal: {stats?.daily_nutrition.target_calories} kcal</p>
            </div>
          </div>

          <div className="glass-panel p-6 rounded-3xl shadow-xl flex flex-col justify-between border-l-8 border-teal-500">
            <div className="flex items-center justify-between mb-2">
              <div>
                <p className="text-slate-400 text-elderly-base font-medium">Protein Consumed</p>
                <h3 className="text-3xl font-extrabold text-slate-100 mt-1">{stats?.protein_today} g</h3>
              </div>
              <CheckCircle2 className="w-10 h-10 text-teal-500 opacity-80" />
            </div>
            <div>
              <div className="w-full bg-slate-800 h-2.5 rounded-full overflow-hidden">
                <div 
                  className="bg-teal-500 h-full rounded-full transition-all duration-500" 
                  style={{ width: `${Math.min(((stats?.protein_today || 0) / (stats?.daily_nutrition.target_protein || 60)) * 100, 100)}%` }}
                />
              </div>
              <p className="text-elderly-base text-slate-400 mt-1.5 font-medium">Goal: {stats?.daily_nutrition.target_protein} g</p>
            </div>
          </div>

          <div className="glass-panel p-6 rounded-3xl shadow-xl flex flex-col justify-between border-l-8 border-indigo-500">
            <div className="flex items-center justify-between mb-2">
              <div>
                <p className="text-slate-400 text-elderly-base font-medium">Water Intake</p>
                <h3 className="text-3xl font-extrabold text-slate-100 mt-1">{displayedWater} ml</h3>
              </div>
              <Droplet className="w-10 h-10 text-indigo-400 opacity-80" />
            </div>
            <div className="flex items-center gap-3">
              <button
                onClick={() => handleWaterUpdate(-250)}
                disabled={displayedWater <= 0}
                aria-label="Decrease water intake by 250 millilitres"
                className="p-3 min-w-[48px] min-h-[48px] bg-slate-900 border border-slate-700 hover:bg-slate-850 rounded-lg text-slate-400 disabled:opacity-40 disabled:cursor-not-allowed"
              >
                <Minus className="w-5 h-5" />
              </button>
              <span className="text-elderly-base font-bold text-slate-300">250ml Cup</span>
              <button
                onClick={() => handleWaterUpdate(250)}
                aria-label="Increase water intake by 250 millilitres"
                className="p-3 min-w-[48px] min-h-[48px] bg-indigo-500/20 border border-indigo-500/40 hover:bg-indigo-500/30 rounded-lg text-indigo-400"
              >
                <Plus className="w-5 h-5" />
              </button>
              <span className="text-elderly-base text-slate-400 ml-auto font-medium">Goal: 2000 ml</span>
            </div>
          </div>

        </section>

        {caregiverMode ? (
          <section className="glass-panel p-8 rounded-3xl shadow-2xl mb-10 border border-indigo-500/30">
            <div className="flex items-center justify-between mb-6 border-b border-slate-800 pb-4">
              <div>
                <h2 className="text-2xl font-extrabold text-indigo-300">Caregiver Clinical Overview</h2>
                <p className="text-slate-400 text-elderly-base">Downloadable summaries and diet compliance reports for doctor consultations.</p>
              </div>
              <button
                onClick={handleExportReport}
                className="py-3 px-6 bg-indigo-600 hover:bg-indigo-500 text-white font-bold rounded-xl shadow-lg flex items-center gap-2 text-elderly-base"
              >
                <Download className="w-5 h-5" /> Export Text Report
              </button>
            </div>
            
            <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
              <div className="space-y-4">
                <h3 className="text-lg font-bold text-slate-200">Patient Nutritional Targets</h3>
                <div className="space-y-3 bg-slate-900/60 p-5 rounded-2xl border border-slate-800">
                  <div className="flex justify-between border-b border-slate-800/80 pb-2 text-elderly-base">
                    <span className="text-slate-400">Target Calories:</span>
                    <span className="font-bold text-slate-200">{stats?.daily_nutrition.target_calories} kcal</span>
                  </div>
                  <div className="flex justify-between border-b border-slate-800/80 pb-2 text-elderly-base">
                    <span className="text-slate-400">Target Protein:</span>
                    <span className="font-bold text-slate-200">{stats?.daily_nutrition.target_protein} g</span>
                  </div>
                  <div className="flex justify-between border-b border-slate-800/80 pb-2 text-elderly-base">
                    <span className="text-slate-400">Target Carbohydrates:</span>
                    <span className="font-bold text-slate-200">{stats?.daily_nutrition.target_carbs} g</span>
                  </div>
                  <div className="flex justify-between border-b border-slate-800/80 pb-2 text-elderly-base">
                    <span className="text-slate-400">Target Fiber:</span>
                    <span className="font-bold text-slate-200">{stats?.daily_nutrition.target_fiber} g</span>
                  </div>
                  <div className="flex justify-between pb-2 text-elderly-base">
                    <span className="text-slate-400">Meal Completion Rate:</span>
                    <span className="font-bold text-emerald-400">{stats?.meal_completion_rate}%</span>
                  </div>
                </div>
              </div>

              <div>
                <h3 className="text-lg font-bold text-slate-200 mb-4">Meal Logging Log Details</h3>
                <div className="space-y-3 max-h-60 overflow-y-auto">
                  {mealLogs.map((log, idx) => (
                    <div key={idx} className="p-4 rounded-xl bg-slate-900 border border-slate-850 flex items-center justify-between gap-3">
                      <div>
                        <span className="font-bold text-slate-300 text-elderly-base capitalize">{log.meal_category.replace('_', ' ').toLowerCase()}</span>
                        <p className="text-elderly-base text-slate-500 mt-0.5">Logged: {new Date(log.logged_at).toLocaleTimeString()}</p>
                        {log.extra_foods_consumed && log.extra_foods_consumed.length > 0 && (
                          <p className="text-elderly-base text-rose-300 mt-1">
                            Extra: {log.extra_foods_consumed.map(extra => `${extra.name} (${extra.quantity})`).join(', ')}
                          </p>
                        )}
                      </div>
                      <span className={`px-3 py-1 rounded-full text-elderly-base font-bold ${
                        log.status === 'FULL' ? 'bg-emerald-500/10 text-emerald-400' :
                        log.status === 'HALF' ? 'bg-amber-500/10 text-amber-400' : 'bg-rose-500/10 text-rose-400'
                      }`}>
                        {log.status}
                      </span>
                    </div>
                  ))}
                  {mealLogs.length === 0 && <p className="text-slate-500 text-elderly-base italic">No meals logged for today yet.</p>}
                </div>
              </div>
            </div>
          </section>
        ) : null}

        <section className="mb-12">
          <div className="flex items-center justify-between mb-6">
            <div>
              <h2 className="text-2xl font-extrabold text-slate-100 tracking-tight">Today's Diet Plans</h2>
              <p className="text-slate-400 text-elderly-base mt-0.5">Clinical meals calculated by the RAG Recommendation Engine.</p>
            </div>
            
            <button
              onClick={handleRefreshPlan}
              disabled={refreshing}
              className="py-3 px-4 bg-slate-900 border border-slate-700 text-slate-300 font-bold rounded-xl flex items-center gap-2 hover:bg-slate-850 transition-all text-elderly-base min-h-[48px]"
            >
              <RefreshCw className={`w-5 h-5 ${refreshing ? 'animate-spin' : ''}`} />
              Re-Calculate Plan
            </button>
          </div>

          <div className="space-y-6">
            {plan?.meals.map((meal) => {
              const log = mealLogs.find(l => l.meal_category === meal.category);
              const isSpeaking = speakingMeal === meal.category;
              
              return (
                <div key={meal.category} className="glass-panel p-6 md:p-8 rounded-3xl shadow-xl border border-slate-800 hover:border-slate-700/80 transition-all">
                  <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-4 border-b border-slate-800 pb-4">
                    <div>
                      <div className="flex items-center gap-3 flex-wrap">
                        <h3 className="text-xl font-extrabold text-slate-200 capitalize tracking-wide">
                          {meal.category.replace('_', ' ').toLowerCase()}
                        </h3>
                        <span className="text-elderly-base bg-indigo-500/10 text-indigo-400 border border-indigo-500/20 px-2 py-0.5 rounded-full font-bold">
                          {meal.calories} kcal
                        </span>
                        <span className="text-elderly-base bg-teal-500/10 text-teal-400 border border-teal-500/20 px-2 py-0.5 rounded-full font-bold">
                          Protein: {meal.protein}g
                        </span>
                      </div>
                      
                      <div className="mt-3 flex flex-wrap gap-2">
                        {meal.food_items.map((item, i) => (
                          <span key={i} className="bg-slate-900 border border-slate-700 px-3 py-1.5 rounded-xl font-bold text-slate-300 text-elderly-base">
                            {item.name} <span className="text-emerald-400 text-elderly-base font-medium">({item.quantity})</span>
                          </span>
                        ))}
                      </div>
                    </div>

                    <div className="flex items-center gap-2 self-start">
                      <button
                        onClick={() => speakMealAloud(meal)}
                        aria-label={isSpeaking ? `Stop reading ${meal.category.replace('_', ' ').toLowerCase()} plan aloud` : `Read ${meal.category.replace('_', ' ').toLowerCase()} plan aloud`}
                        className={`p-3 min-w-[48px] min-h-[48px] rounded-xl border flex items-center justify-center transition-all ${
                          isSpeaking 
                            ? 'bg-rose-500/10 border-rose-500 text-rose-400' 
                            : 'bg-slate-900 border-slate-800 text-slate-400 hover:border-slate-700'
                        }`}
                        title="Read plan aloud"
                      >
                        {isSpeaking ? <VolumeX className="w-5 h-5 animate-bounce" /> : <Volume2 className="w-5 h-5" />}
                      </button>

                      <div className="bg-slate-900 p-1.5 rounded-2xl flex gap-1 border border-slate-800">
                        {['SKIPPED', 'HALF', 'FULL'].map((st) => (
                          <button
                            key={st}
                            onClick={() => handleLogMeal(meal.category, st as any)}
                            className={`py-2.5 px-4 rounded-xl text-elderly-base font-extrabold uppercase transition-all min-h-[48px] ${
                              log?.status === st
                                ? st === 'FULL' ? 'bg-emerald-500 text-slate-950 font-bold' :
                                  st === 'HALF' ? 'bg-amber-500 text-slate-950 font-bold' : 'bg-rose-500 text-white font-bold'
                                : 'text-slate-400 hover:bg-slate-800'
                            }`}
                          >
                            {st}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  <p className="text-slate-400 italic text-elderly-base mb-4 leading-relaxed">
                    {meal.selection_reason}
                  </p>

                  <div className="flex items-center gap-3 bg-slate-900/30 p-3 rounded-2xl border border-slate-850">
                    <div className="relative flex-1">
                      <input
                        type="text"
                        placeholder="Log extra foods (e.g. 1 samosa, sweets)..."
                        value={extraFoodInputs[meal.category] || ''}
                        onChange={(e) => {
                          const val = e.target.value;
                          setExtraFoodInputs(prev => ({ ...prev, [meal.category]: val }));
                        }}
                        className="w-full bg-slate-900/50 border border-slate-800 rounded-xl py-3 px-4 pr-16 text-slate-100 text-elderly-base focus:outline-none focus:border-emerald-500 min-h-[48px]"
                      />
                      <button
                        onClick={() => startSpeechRecognition(meal.category)}
                        aria-label={activeVoiceField === meal.category && listening ? `Stop voice input for extra food at ${meal.category.replace('_', ' ').toLowerCase()}` : `Start voice input for extra food at ${meal.category.replace('_', ' ').toLowerCase()}`}
                        className={`absolute right-2 top-1/2 -translate-y-1/2 p-2.5 min-w-[44px] min-h-[44px] rounded-lg transition-colors ${
                          activeVoiceField === meal.category && listening
                            ? 'bg-rose-500 text-white'
                            : 'text-slate-500 hover:text-slate-300'
                        }`}
                        title="Voice dictation"
                      >
                        {activeVoiceField === meal.category && listening ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
                      </button>
                    </div>

                    <button
                      onClick={() => handleLogExtraFood(meal.category)}
                      className="py-3 px-4 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-400 border border-emerald-500/30 font-bold rounded-xl text-elderly-base transition-colors shrink-0 min-h-[48px]"
                    >
                      Save Extra
                    </button>
                  </div>

                  {log?.extra_foods_consumed && log.extra_foods_consumed.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2 items-center">
                      <span className="text-elderly-base text-slate-500 font-bold">Extra eaten:</span>
                      {log.extra_foods_consumed.map((extra, idx) => (
                        <span key={idx} className="bg-rose-500/10 border border-rose-500/20 text-rose-300 text-elderly-base px-2.5 py-1 rounded-lg font-bold">
                          {extra.name} ({extra.quantity})
                        </span>
                      ))}
                    </div>
                  )}

                </div>
              );
            })}
          </div>
        </section>

        <section className="mt-10">
          <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
            <h2 className="text-2xl font-extrabold text-slate-100">Trends</h2>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setChartRange('week')}
                className={`py-3 px-5 rounded-xl font-bold text-elderly-base min-h-[48px] border ${
                  chartRange === 'week'
                    ? 'bg-emerald-500 text-slate-950 border-emerald-400'
                    : 'bg-slate-900 text-slate-200 border-slate-700'
                }`}
              >
                Week
              </button>
              <button
                type="button"
                onClick={() => setChartRange('month')}
                className={`py-3 px-5 rounded-xl font-bold text-elderly-base min-h-[48px] border ${
                  chartRange === 'month'
                    ? 'bg-emerald-500 text-slate-950 border-emerald-400'
                    : 'bg-slate-900 text-slate-200 border-slate-700'
                }`}
              >
                Month
              </button>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-8">
          
          <div className="glass-panel p-6 rounded-3xl shadow-xl">
            <h3 className="text-lg font-extrabold text-slate-200 mb-4">
              {chartRange === 'week' ? 'Weekly Hydration (ml)' : 'Monthly Hydration (ml)'}
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={waterChartData}>
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={chartRange === 'month' ? monthTickSize : chartTickSize} tickLine={false} interval={chartRange === 'month' ? 4 : 0} />
                  <YAxis stroke="#94a3b8" fontSize={chartTickSize} tickLine={false} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                  <Bar dataKey="amount" fill="#6366f1" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="glass-panel p-6 rounded-3xl shadow-xl">
            <h3 className="text-lg font-extrabold text-slate-200 mb-4">
              {chartRange === 'week' ? 'Weekly Diet Compliance (%)' : 'Monthly Diet Compliance (%)'}
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={completionChartData}>
                  <XAxis dataKey="name" stroke="#94a3b8" fontSize={chartRange === 'month' ? monthTickSize : chartTickSize} tickLine={false} interval={chartRange === 'month' ? 4 : 0} />
                  <YAxis stroke="#94a3b8" fontSize={chartTickSize} tickLine={false} domain={[0, 100]} />
                  <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                  <CartesianGrid stroke="#334155" strokeDasharray="3 3" vertical={false} />
                  <Line type="monotone" dataKey="rate" stroke="#10b981" strokeWidth={3} dot={{ fill: '#10b981', r: 4 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          {chartRange === 'month' && (
            <div className="glass-panel p-6 rounded-3xl shadow-xl md:col-span-2">
              <h3 className="text-lg font-extrabold text-slate-200 mb-4">Monthly Logged Calories</h3>
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={calorieChartData}>
                    <XAxis dataKey="name" stroke="#94a3b8" fontSize={monthTickSize} tickLine={false} interval={4} />
                    <YAxis stroke="#94a3b8" fontSize={chartTickSize} tickLine={false} />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                    <Bar dataKey="calories" fill="#10b981" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          </div>
        </section>

      </main>
    </div>
  );
};

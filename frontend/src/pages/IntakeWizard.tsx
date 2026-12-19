import React, { useEffect, useRef, useState } from 'react';
import { profileAPI, plannerAPI } from '../services/api';
import { Profile, MedicalHistory } from '../types';
import { UserRound, Stethoscope, AlertTriangle, ShieldCheck, Banknote, MapPin, ArrowRight, ArrowLeft, Mic, MicOff, Contrast } from 'lucide-react';
import { formatApiError, isNotFound } from '../utils/apiError';
import { applyHighContrast, readHighContrastPreference } from '../utils/highContrast';
import { UiModeToggle } from '../components/UiModeToggle';

interface WizardProps {
  onComplete: () => void;
  standalone?: boolean;
}

const DEFAULT_PROFILE: Profile = {
  name: '',
  age: 65,
  gender: 'Male',
  height: 165,
  weight: 65,
  native_place: '',
  country: 'India',
  state: '',
  food_preference: 'Vegetarian',
  activity_level: 'Sedentary',
  sleep_schedule: '22:00 - 06:00',
  economic_condition: 'Medium',
  regional_cuisine: 'South Indian',
};

const DEFAULT_MEDICAL: MedicalHistory = {
  diabetes: false,
  hypertension: false,
  heart_disease: false,
  kidney_disease: false,
  liver_disease: false,
  thyroid: false,
  cholesterol: false,
  arthritis: false,
  osteoporosis: false,
  digestive_disorders: false,
  others: '',
};

const SAVE_STEPS = [
  'Personal Info',
  'Medical Conditions',
  'Allergies',
  'Food Preferences',
] as const;

function mapProfile(data: Profile): Profile {
  return {
    name: data.name ?? '',
    age: data.age ?? 65,
    gender: data.gender ?? 'Male',
    height: data.height ?? 165,
    weight: data.weight ?? 65,
    native_place: data.native_place ?? '',
    country: data.country ?? 'India',
    state: data.state ?? '',
    food_preference: data.food_preference ?? 'Vegetarian',
    religion: data.religion,
    occupation: data.occupation,
    activity_level: data.activity_level ?? 'Sedentary',
    sleep_schedule: data.sleep_schedule ?? '22:00 - 06:00',
    economic_condition: data.economic_condition ?? 'Medium',
    regional_cuisine: data.regional_cuisine ?? 'South Indian',
    bmi: data.bmi,
    created_at: data.created_at,
  };
}

function mapMedical(data: MedicalHistory): MedicalHistory {
  return {
    diabetes: !!data.diabetes,
    hypertension: !!data.hypertension,
    heart_disease: !!data.heart_disease,
    kidney_disease: !!data.kidney_disease,
    liver_disease: !!data.liver_disease,
    thyroid: !!data.thyroid,
    cholesterol: !!data.cholesterol,
    arthritis: !!data.arthritis,
    osteoporosis: !!data.osteoporosis,
    digestive_disorders: !!data.digestive_disorders,
    others: data.others ?? '',
  };
}

export const IntakeWizard: React.FC<WizardProps> = ({ onComplete, standalone = true }) => {
  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [hydrating, setHydrating] = useState(true);
  const [error, setError] = useState('');
  const [existingProfile, setExistingProfile] = useState(false);
  const [loadFailed, setLoadFailed] = useState(false);
  const [listeningField, setListeningField] = useState<string | null>(null);
  const [highContrast, setHighContrast] = useState(readHighContrastPreference());
  const recognitionRef = useRef<any>(null);

  const toggleHighContrast = () => {
    const next = !highContrast;
    applyHighContrast(next);
    setHighContrast(next);
  };

  const [profile, setProfile] = useState<Profile>(DEFAULT_PROFILE);
  const [medical, setMedical] = useState<MedicalHistory>(DEFAULT_MEDICAL);
  const [allergyInput, setAllergyInput] = useState('');
  const [allergies, setAllergies] = useState<string[]>([]);
  const [likeInput, setLikeInput] = useState('');
  const [likes, setLikes] = useState<string[]>([]);
  const [dislikeInput, setDislikeInput] = useState('');
  const [dislikes, setDislikes] = useState<string[]>([]);

  const loadWizardState = async (options?: { keepError?: boolean }) => {
    setHydrating(true);
    if (!options?.keepError) {
      setError('');
    }
    setLoadFailed(false);

    try {
      const loadedProfile = await profileAPI.getProfile();
      setExistingProfile(true);
      setProfile(mapProfile(loadedProfile));

      try {
        const [loadedMedical, loadedAllergies, loadedPreferences] = await Promise.all([
          profileAPI.getMedicalHistory(),
          profileAPI.getAllergies(),
          profileAPI.getPreferences(),
        ]);
        setMedical(mapMedical(loadedMedical));
        setAllergies(loadedAllergies);
        setLikes(loadedPreferences.likes);
        setDislikes(loadedPreferences.dislikes);
      } catch (detailErr: any) {
        setLoadFailed(true);
        setError(formatApiError(detailErr, 'Could not load your saved medical details, allergies, or preferences. Saving is blocked to protect your existing profile.'));
      }
    } catch (err: any) {
      if (isNotFound(err)) {
        setExistingProfile(false);
        setProfile(DEFAULT_PROFILE);
        try {
          const [loadedMedical, loadedAllergies, loadedPreferences] = await Promise.all([
            profileAPI.getMedicalHistory(),
            profileAPI.getAllergies(),
            profileAPI.getPreferences(),
          ]);
          setMedical(mapMedical(loadedMedical));
          setAllergies(loadedAllergies);
          setLikes(loadedPreferences.likes);
          setDislikes(loadedPreferences.dislikes);
        } catch {
          setMedical(DEFAULT_MEDICAL);
          setAllergies([]);
          setLikes([]);
          setDislikes([]);
        }
      } else {
        setExistingProfile(true);
        setLoadFailed(true);
        setError(formatApiError(err, 'Could not load your existing health profile. Saving is blocked until the profile can be loaded.'));
      }
    } finally {
      setHydrating(false);
    }
  };

  useEffect(() => {
    loadWizardState();
    return () => {
      if (recognitionRef.current) {
        recognitionRef.current.abort();
      }
    };
  }, []);

  const handleProfileChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
    const { name, value } = e.target;
    setProfile(prev => {
      const updated = { ...prev };
      const key = name as keyof Profile;
      if (key === 'age' || key === 'height' || key === 'weight') {
        (updated as any)[key] = Number(value);
      } else {
        (updated as any)[key] = value;
      }
      return updated;
    });
  };

  const handleMedicalToggle = (key: keyof Omit<MedicalHistory, 'others'>) => {
    setMedical(prev => ({
      ...prev,
      [key]: !prev[key]
    }));
  };

  const addAllergy = () => {
    if (allergyInput.trim() && !allergies.includes(allergyInput.trim())) {
      setAllergies([...allergies, allergyInput.trim()]);
      setAllergyInput('');
    }
  };

  const removeAllergy = (idx: number) => {
    setAllergies(allergies.filter((_, i) => i !== idx));
  };

  const addLike = () => {
    if (likeInput.trim() && !likes.includes(likeInput.trim())) {
      setLikes([...likes, likeInput.trim()]);
      setLikeInput('');
    }
  };

  const removeLike = (idx: number) => {
    setLikes(likes.filter((_, i) => i !== idx));
  };

  const addDislike = () => {
    if (dislikeInput.trim() && !dislikes.includes(dislikeInput.trim())) {
      setDislikes([...dislikes, dislikeInput.trim()]);
      setDislikeInput('');
    }
  };

  const removeDislike = (idx: number) => {
    setDislikes(dislikes.filter((_, i) => i !== idx));
  };

  const validateRequiredFields = (): string | null => {
    if (!profile.name.trim()) {
      return 'Please enter a full name before continuing.';
    }
    if (!Number.isFinite(profile.age) || profile.age < 60 || profile.age > 120) {
      return 'Age must be between 60 and 120 years.';
    }
    if (!Number.isFinite(profile.height) || profile.height <= 0) {
      return 'Height must be greater than 0 cm.';
    }
    if (!Number.isFinite(profile.weight) || profile.weight <= 0) {
      return 'Weight must be greater than 0 kg.';
    }
    return null;
  };

  const startSpeechRecognition = (field: string, applyTranscript: (transcript: string) => void) => {
    if (listeningField === field) {
      recognitionRef.current?.stop();
      setListeningField(null);
      return;
    }

    if (recognitionRef.current) {
      recognitionRef.current.abort();
    }

    const SpeechRecognition = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Voice input (Speech Recognition) is not supported on this browser or connection. Note: Chrome/Safari are recommended, and a secure connection (HTTPS or localhost) is required.');
      return;
    }

    try {
      const recognition = new SpeechRecognition();
      recognition.lang = 'en-IN';
      recognition.interimResults = false;
      recognition.maxAlternatives = 1;
      recognitionRef.current = recognition;

      recognition.onstart = () => setListeningField(field);
      recognition.onresult = (event: any) => {
        const transcript = event.results[0][0].transcript;
        applyTranscript(transcript);
      };
      recognition.onerror = (event: any) => {
        if (event.error === 'not-allowed') {
          alert('Microphone permission was denied. Please allow microphone access in your browser settings to use voice dictation.');
        } else if (event.error !== 'no-speech' && event.error !== 'aborted') {
          alert(`Speech recognition error: ${event.error}`);
        }
        setListeningField(null);
      };
      recognition.onend = () => {
        setListeningField(null);
        recognitionRef.current = null;
      };
      recognition.start();
    } catch (e: any) {
      alert(`Failed to start speech recognition: ${e.message || e}`);
      setListeningField(null);
    }
  };

  const MicButton = ({ field, label, onTranscript }: { field: string; label: string; onTranscript: (text: string) => void }) => (
    <button
      type="button"
      onClick={() => startSpeechRecognition(field, onTranscript)}
      aria-label={listeningField === field ? `Stop voice input for ${label}` : `Start voice input for ${label}`}
      className={`p-3 rounded-xl border flex items-center justify-center transition-colors shrink-0 ${
        listeningField === field
          ? 'bg-rose-500 border-rose-500 text-white'
          : 'bg-slate-900 border-slate-700 text-slate-300 hover:border-slate-500'
      }`}
    >
      {listeningField === field ? <MicOff className="w-5 h-5" /> : <Mic className="w-5 h-5" />}
    </button>
  );

  const heightM = profile.height > 0 ? profile.height / 100 : 0;
  const calculatedBmi = heightM > 0 && profile.weight > 0
    ? (profile.weight / (heightM * heightM)).toFixed(1)
    : null;
  const bmiStatus = calculatedBmi === null
    ? ''
    : Number(calculatedBmi) < 18.5
      ? 'Underweight'
      : Number(calculatedBmi) < 25
        ? 'Normal'
        : Number(calculatedBmi) < 30
          ? 'Overweight'
          : 'Obese';

  const handleNext = () => {
    const validationError = validateRequiredFields();
    if (validationError) {
      setError(validationError);
      setStep(1);
      return;
    }
    setError('');
    setStep(step + 1);
  };

  const handleSave = async () => {
    const validationError = validateRequiredFields();
    if (validationError) {
      setError(validationError);
      setStep(1);
      return;
    }
    if (loadFailed && existingProfile) {
      setError('Your existing profile could not be loaded. Saving is blocked so current medical details are not overwritten.');
      return;
    }

    setLoading(true);
    setError('');
    const likesToSave = likeInput.trim() && !likes.includes(likeInput.trim())
      ? [...likes, likeInput.trim()]
      : likes;
    const dislikesToSave = dislikeInput.trim() && !dislikes.includes(dislikeInput.trim())
      ? [...dislikes, dislikeInput.trim()]
      : dislikes;
    const allergiesToSave = allergyInput.trim() && !allergies.includes(allergyInput.trim())
      ? [...allergies, allergyInput.trim()]
      : allergies;

    const saveActions = [
      () => profileAPI.updateProfile(profile),
      () => profileAPI.updateMedicalHistory(medical),
      () => profileAPI.updateAllergies(allergiesToSave),
      () => profileAPI.updatePreferences(likesToSave, dislikesToSave),
    ];

    for (let i = 0; i < saveActions.length; i += 1) {
      try {
        await saveActions[i]();
      } catch (err: any) {
        const message = formatApiError(err, 'Please check the fields and try again.');
        setError(`Failed to save ${SAVE_STEPS[i]}. ${message}`);
        // Re-fetch only when a saved profile already exists. Onboarding/404 must keep in-progress answers.
        if (existingProfile) {
          await loadWizardState({ keepError: true });
        }
        setLoading(false);
        return;
      }
    }

    try {
      await plannerAPI.regeneratePlan();
    } catch (err: any) {
      setError(formatApiError(err, 'Profile saved, but the meal plan could not be regenerated. Please try saving again.'));
      setLoading(false);
      return;
    }

    setLoading(false);
    onComplete();
  };

  const stepsList = [
    { title: 'Personal Info', icon: UserRound },
    { title: 'Medical Conditions', icon: Stethoscope },
    { title: 'Allergies & Preferences', icon: AlertTriangle },
    { title: 'Socio-Economic & Region', icon: Banknote },
  ];

  if (hydrating) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-slate-100">
        <div className="w-12 h-12 border-4 border-emerald-500 border-t-transparent rounded-full animate-spin mb-4" />
        <p className="text-elderly-base font-medium">Loading your saved health profile...</p>
      </div>
    );
  }

  if (loadFailed) {
    return (
      <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center text-slate-100 px-4 relative">
        {standalone && (
        <div className="absolute top-4 right-4 z-20 flex flex-wrap items-center justify-end gap-2">
          <UiModeToggle />
          <button
            type="button"
            onClick={toggleHighContrast}
            aria-pressed={highContrast}
            aria-label={highContrast ? 'Turn off high contrast' : 'Turn on high contrast'}
            className={`flex items-center gap-2 py-2.5 px-4 rounded-xl border font-bold text-elderly-base ${
              highContrast
                ? 'bg-yellow-400 text-black border-yellow-300'
                : 'bg-slate-900 border-slate-700 text-slate-300'
            }`}
          >
            <Contrast className="w-5 h-5" />
            {highContrast ? 'High Contrast On' : 'High Contrast'}
          </button>
        </div>
        )}
        <div className="w-full max-w-lg glass-panel rounded-3xl p-8 text-center space-y-5">
          <p className="text-elderly-lg font-semibold text-rose-200">
            {error || 'Could not load the health intake form. Please try again.'}
          </p>
          <button
            type="button"
            onClick={() => loadWizardState()}
            className="py-3 px-8 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 text-slate-950 font-bold text-elderly-base"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-950 py-12 px-4 relative overflow-hidden flex items-center justify-center">
      {standalone && (
      <div className="absolute top-4 right-4 z-20 flex flex-wrap items-center justify-end gap-2">
        <UiModeToggle />
        <button
          type="button"
          onClick={toggleHighContrast}
          aria-pressed={highContrast}
          aria-label={highContrast ? 'Turn off high contrast' : 'Turn on high contrast'}
          className={`flex items-center gap-2 py-2.5 px-4 rounded-xl border font-bold text-elderly-base ${
            highContrast
              ? 'bg-yellow-400 text-black border-yellow-300'
              : 'bg-slate-900 border-slate-700 text-slate-300'
          }`}
        >
          <Contrast className="w-5 h-5" />
          {highContrast ? 'High Contrast On' : 'High Contrast'}
        </button>
      </div>
      )}
      <div className="absolute top-10 left-10 w-80 h-80 bg-teal-500/5 rounded-full blur-3xl" />
      <div className="absolute bottom-10 right-10 w-80 h-80 bg-indigo-500/5 rounded-full blur-3xl" />

      <div className="w-full max-w-3xl glass-panel rounded-3xl p-6 md:p-10 shadow-2xl relative z-10 my-4">
        <div className="mb-8">
          <h1 className="text-3xl font-extrabold text-slate-100 text-center tracking-tight mb-2">
            Elderly Health Intake Wizard
          </h1>
          <p className="text-center text-slate-400 text-elderly-base mb-6">
            Help us understand your health profile to customize a clinical meal plan.
          </p>
          
          <div className="grid grid-cols-4 gap-2 border-b border-slate-800 pb-6">
            {stepsList.map((s, idx) => {
              const StepIcon = s.icon;
              const isActive = step === idx + 1;
              const isPast = step > idx + 1;
              return (
                <div key={idx} className="flex flex-col items-center text-center">
                  <div className={`w-12 h-12 rounded-xl flex items-center justify-center mb-2 transition-all ${
                    isActive 
                      ? 'bg-emerald-500 text-slate-950 font-bold scale-110 shadow-lg shadow-emerald-500/10' 
                      : isPast 
                        ? 'bg-emerald-500/20 text-emerald-400' 
                        : 'bg-slate-900 text-slate-500'
                  }`}>
                    <StepIcon className="w-6 h-6" />
                  </div>
                  <span className={`text-elderly-base hidden md:inline font-medium ${
                    isActive ? 'text-emerald-400' : isPast ? 'text-slate-300' : 'text-slate-500'
                  }`}>
                    {s.title}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {error && (
          <div className="mb-6 p-4 rounded-xl bg-rose-500/10 border border-rose-500/20 text-rose-200 text-elderly-base">
            {error}
          </div>
        )}

        {step === 1 && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-emerald-400 border-l-4 border-emerald-500 pl-3 mb-4">
              Step 1: Personal Demographic Details
            </h2>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Full Name</label>
                <div className="flex gap-2">
                  <input
                    type="text"
                    name="name"
                    required
                    value={profile.name}
                    onChange={handleProfileChange}
                    placeholder="e.g. John Doe"
                    className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                  />
                  <MicButton
                    field="name"
                    label="full name"
                    onTranscript={(text) => setProfile(prev => ({ ...prev, name: text.trim() }))}
                  />
                </div>
              </div>

              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Age (Years)</label>
                <input
                  type="number"
                  name="age"
                  required
                  min={60}
                  max={120}
                  value={profile.age}
                  onChange={handleProfileChange}
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                />
              </div>

              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Gender</label>
                <select
                  name="gender"
                  value={profile.gender}
                  onChange={handleProfileChange}
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                >
                  <option value="Male">Male</option>
                  <option value="Female">Female</option>
                  <option value="Other">Other</option>
                </select>
              </div>

              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Height (cm)</label>
                  <input
                    type="number"
                    name="height"
                    required
                    min={1}
                    value={profile.height}
                    onChange={handleProfileChange}
                    className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                  />
                </div>
                <div>
                  <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Weight (kg)</label>
                  <input
                    type="number"
                    name="weight"
                    required
                    min={1}
                    value={profile.weight}
                    onChange={handleProfileChange}
                    className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                  />
                </div>
              </div>

              <div className="md:col-span-2 bg-emerald-500/10 border border-emerald-500/30 rounded-2xl px-5 py-4 flex items-center justify-between">
                <div>
                  <p className="text-slate-300 text-elderly-base font-medium">Body Mass Index (BMI)</p>
                  <p className="text-3xl font-extrabold text-slate-100 mt-1">
                    {calculatedBmi ?? '—'}
                  </p>
                </div>
                {bmiStatus && (
                  <span className="text-elderly-base bg-emerald-500/20 text-emerald-300 px-3 py-1 rounded-full font-bold">
                    {bmiStatus}
                  </span>
                )}
              </div>

              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Daily Activity Level</label>
                <select
                  name="activity_level"
                  value={profile.activity_level}
                  onChange={handleProfileChange}
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                >
                  <option value="Sedentary">Sedentary (No exercise, mostly sitting)</option>
                  <option value="Lightly Active">Lightly Active (Light walks, housework)</option>
                  <option value="Moderately Active">Moderately Active (Regular walking, gardening)</option>
                  <option value="Very Active">Very Active (Physical work, swimming, sports)</option>
                </select>
              </div>

              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Dietary Preference</label>
                <select
                  name="food_preference"
                  value={profile.food_preference}
                  onChange={handleProfileChange}
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                >
                  <option value="Vegetarian">Vegetarian (Strict Veg)</option>
                  <option value="Veg (with Egg)">Veg (Includes Egg)</option>
                  <option value="Non-Vegetarian">Non-Vegetarian</option>
                  <option value="Vegan">Vegan (No Dairy)</option>
                </select>
              </div>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-emerald-400 border-l-4 border-emerald-500 pl-3 mb-4">
              Step 2: Chronic Diseases & Health Disorders
            </h2>
            <p className="text-slate-400 text-elderly-base mb-4">
              Select all diagnosed conditions. This is vital to prevent harmful dietary recommendations.
            </p>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {Object.keys(medical).map((key) => {
                if (key === 'others') return null;
                const fieldKey = key as keyof Omit<MedicalHistory, 'others'>;
                return (
                  <button
                    key={key}
                    type="button"
                    onClick={() => handleMedicalToggle(fieldKey)}
                    className={`p-4 rounded-xl border flex items-center justify-between text-left transition-all min-h-[56px] ${
                      medical[fieldKey]
                        ? 'bg-emerald-500/10 border-emerald-500 text-emerald-300 font-semibold shadow-md shadow-emerald-500/5'
                        : 'bg-slate-900/50 border-slate-800 text-slate-400 hover:border-slate-700'
                    }`}
                  >
                    <span className="capitalize text-elderly-base">{key.replace('_', ' ')}</span>
                    <div className={`w-6 h-6 rounded-full border flex items-center justify-center ${
                      medical[fieldKey] ? 'border-emerald-500 bg-emerald-500 text-slate-950' : 'border-slate-700'
                    }`}>
                      {medical[fieldKey] && <div className="w-2.5 h-2.5 bg-slate-950 rounded-full" />}
                    </div>
                  </button>
                );
              })}
            </div>

            <div>
              <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Other Disorders or Comments</label>
              <div className="flex gap-2 items-start">
                <textarea
                  name="others"
                  value={medical.others || ''}
                  onChange={(e) => setMedical(prev => ({ ...prev, others: e.target.value }))}
                  placeholder="Mention any other conditions, digestive issues, or special doctor's advice..."
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base h-24"
                />
                <MicButton
                  field="others"
                  label="other disorders"
                  onTranscript={(text) => setMedical(prev => ({
                    ...prev,
                    others: `${(prev.others || '').trim()} ${text}`.trim(),
                  }))}
                />
              </div>
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-emerald-400 border-l-4 border-emerald-500 pl-3 mb-4">
              Step 3: Food Allergies and Preferences
            </h2>

            <div className="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80">
              <label className="block text-slate-300 font-bold mb-2 text-elderly-base flex items-center gap-2">
                <AlertTriangle className="w-5 h-5 text-amber-500" /> Food Allergies / Intolerances
              </label>
              <div className="flex gap-2 mb-3">
                <input
                  type="text"
                  value={allergyInput}
                  onChange={(e) => setAllergyInput(e.target.value)}
                  placeholder="e.g. Peanuts, Milk, Gluten"
                  className="flex-1 bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                />
                <MicButton
                  field="allergy"
                  label="allergies"
                  onTranscript={(text) => setAllergyInput(text.trim())}
                />
                <button
                  type="button"
                  onClick={addAllergy}
                  className="bg-emerald-500 text-slate-950 px-5 rounded-xl font-bold hover:brightness-110 text-elderly-base"
                >
                  Add
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {allergies.map((alg, idx) => (
                  <span key={idx} className="bg-rose-500/10 border border-rose-500/30 text-rose-300 px-3 py-1.5 rounded-lg text-elderly-base font-medium flex items-center gap-1">
                    {alg}
                    <button type="button" onClick={() => removeAllergy(idx)} className="hover:text-white font-bold ml-1" aria-label={`Remove allergy ${alg}`}>×</button>
                  </span>
                ))}
                {allergies.length === 0 && <p className="text-slate-500 text-elderly-base">No allergies added yet.</p>}
              </div>
            </div>

            <div className="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80">
              <label className="block text-slate-300 font-bold mb-2 text-elderly-base">Foods Disliked (Will be excluded)</label>
              <div className="flex gap-2 mb-3">
                <input
                  type="text"
                  value={dislikeInput}
                  onChange={(e) => setDislikeInput(e.target.value)}
                  placeholder="e.g. Bitter gourd, Mushrooms, Papaya"
                  className="flex-1 bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                />
                <MicButton
                  field="dislike"
                  label="disliked foods"
                  onTranscript={(text) => setDislikeInput(text.trim())}
                />
                <button
                  type="button"
                  onClick={addDislike}
                  className="bg-emerald-500 text-slate-950 px-5 rounded-xl font-bold hover:brightness-110 text-elderly-base"
                >
                  Add
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {dislikes.map((dis, idx) => (
                  <span key={idx} className="bg-amber-500/10 border border-amber-500/20 text-amber-300 px-3 py-1.5 rounded-lg text-elderly-base font-medium flex items-center gap-1">
                    {dis}
                    <button type="button" onClick={() => removeDislike(idx)} className="hover:text-white font-bold ml-1" aria-label={`Remove disliked food ${dis}`}>×</button>
                  </span>
                ))}
                {dislikes.length === 0 && <p className="text-slate-500 text-elderly-base">No disliked foods listed.</p>}
              </div>
            </div>

            <div className="bg-slate-900/40 p-5 rounded-2xl border border-slate-800/80">
              <label className="block text-slate-300 font-bold mb-2 text-elderly-base">Favorite Foods (Preferred if healthy)</label>
              <div className="flex gap-2 mb-3">
                <input
                  type="text"
                  value={likeInput}
                  onChange={(e) => setLikeInput(e.target.value)}
                  placeholder="e.g. Oats upma, Apple, Moong dal"
                  className="flex-1 bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                />
                <MicButton
                  field="like"
                  label="favorite foods"
                  onTranscript={(text) => setLikeInput(text.trim())}
                />
                <button
                  type="button"
                  onClick={addLike}
                  className="bg-emerald-500 text-slate-950 px-5 rounded-xl font-bold hover:brightness-110 text-elderly-base"
                >
                  Add
                </button>
              </div>
              <div className="flex flex-wrap gap-2">
                {likes.map((lk, idx) => (
                  <span key={idx} className="bg-emerald-500/10 border border-emerald-500/20 text-emerald-300 px-3 py-1.5 rounded-lg text-elderly-base font-medium flex items-center gap-1">
                    {lk}
                    <button type="button" onClick={() => removeLike(idx)} className="hover:text-white font-bold ml-1" aria-label={`Remove favorite food ${lk}`}>×</button>
                  </span>
                ))}
                {likes.length === 0 && <p className="text-slate-500 text-elderly-base">No favorite foods listed.</p>}
              </div>
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-6">
            <h2 className="text-xl font-bold text-emerald-400 border-l-4 border-emerald-500 pl-3 mb-4">
              Step 4: Economic Status and Cuisine Preference
            </h2>

            <div>
              <label className="block text-slate-300 font-bold mb-3 text-elderly-base flex items-center gap-2">
                <Banknote className="w-5 h-5 text-emerald-400" /> Economic Budget Category
              </label>
              <p className="text-slate-400 text-elderly-base mb-4">
                This prevents the planner from recommending expensive imported products (e.g. avocados, salmon) for budget constraints, substituting affordable local items instead.
              </p>
              
              <div className="grid grid-cols-3 gap-4">
                {['Low', 'Medium', 'High'].map((budgetOpt) => (
                  <button
                    key={budgetOpt}
                    type="button"
                    onClick={() => setProfile(prev => ({ ...prev, economic_condition: budgetOpt }))}
                    className={`p-4 rounded-xl border font-bold text-center transition-all text-elderly-base min-h-[56px] ${
                      profile.economic_condition === budgetOpt
                        ? 'bg-emerald-500 text-slate-950 border-emerald-500 shadow-md shadow-emerald-500/10'
                        : 'bg-slate-900/50 border-slate-800 text-slate-400 hover:border-slate-700'
                    }`}
                  >
                    {budgetOpt} Cost
                  </button>
                ))}
              </div>
            </div>

            <div>
              <label className="block text-slate-300 font-bold mb-3 text-elderly-base flex items-center gap-2">
                <MapPin className="w-5 h-5 text-emerald-400" /> Regional Cuisine Style
              </label>
              <p className="text-slate-400 text-elderly-base mb-4">
                Select the food culture you are accustomed to, so that the meal plan compiles familiar ingredients.
              </p>
              
              <select
                name="regional_cuisine"
                value={profile.regional_cuisine}
                onChange={handleProfileChange}
                className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
              >
                <option value="South Indian">South Indian (Idli, Dosa, Rice-Sambar, Avial)</option>
                <option value="North Indian">North Indian (Phulka, Dalia, Dal Tadka, Khichdi)</option>
                <option value="Bengali">Bengali (Macher Jhol, Rice, Alu Posto)</option>
                <option value="Punjabi">Punjabi (Chilla, Roti, Dal Fry, Curd)</option>
                <option value="Andhra">Andhra (Spiced Lentils, Rice, Vegetable Stew)</option>
                <option value="Tamil">Tamil (Steamed grains, Sambar, Rasam, Sundal)</option>
                <option value="Kerala">Kerala (Puttu, Brown Rice, Fish curry, Coconut gravies)</option>
              </select>
            </div>
            
            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">Native Place</label>
                <input
                  type="text"
                  name="native_place"
                  value={profile.native_place || ''}
                  onChange={handleProfileChange}
                  placeholder="e.g. Nellore, Ludhiana"
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                />
              </div>
              <div>
                <label className="block text-slate-300 font-medium mb-2 text-elderly-base">State</label>
                <input
                  type="text"
                  name="state"
                  value={profile.state || ''}
                  onChange={handleProfileChange}
                  placeholder="e.g. Andhra Pradesh"
                  className="w-full bg-slate-900/50 border border-slate-700 rounded-xl py-3 px-4 text-slate-100 focus:outline-none focus:border-emerald-500 text-elderly-base"
                />
              </div>
            </div>
          </div>
        )}

        <div className="flex items-center justify-between border-t border-slate-800 pt-8 mt-8">
          {step > 1 ? (
            <button
              type="button"
              onClick={() => setStep(step - 1)}
              className="py-3 px-6 rounded-xl border border-slate-700 text-slate-300 font-semibold hover:bg-slate-900 active:scale-[0.98] transition-all flex items-center gap-2 text-elderly-base"
            >
              <ArrowLeft className="w-5 h-5" /> Back
            </button>
          ) : (
            <div />
          )}

          {step < 4 ? (
            <button
              type="button"
              onClick={handleNext}
              className="py-3 px-6 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 text-slate-950 font-bold hover:brightness-110 active:scale-[0.98] transition-all flex items-center gap-2 shadow-lg shadow-emerald-500/10 text-elderly-base"
            >
              Next Step <ArrowRight className="w-5 h-5" />
            </button>
          ) : (
            <button
              type="button"
              onClick={handleSave}
              disabled={loading || (loadFailed && existingProfile)}
              className="py-3 px-8 rounded-xl bg-gradient-to-r from-emerald-500 to-teal-400 text-slate-950 font-extrabold hover:brightness-110 active:scale-[0.98] transition-all flex items-center gap-2 shadow-lg shadow-emerald-500/15 text-elderly-lg disabled:opacity-50"
            >
              {loading ? (
                <span className="w-6 h-6 border-2 border-slate-950 border-t-transparent rounded-full animate-spin" />
              ) : (
                <>
                  Complete & Save Profile <ShieldCheck className="w-6 h-6" />
                </>
              )}
            </button>
          )}
        </div>
      </div>
    </div>
  );
};

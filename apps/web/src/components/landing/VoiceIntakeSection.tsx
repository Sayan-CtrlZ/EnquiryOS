import { useEffect, useRef, useState } from "react";
import {
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useSpring,
  useTransform,
  type MotionValue,
} from "motion/react";
import { Pause, Play } from "lucide-react";
import { VoiceColorIcon } from "@/components/ui/brand-icons";

interface VoiceSample {
  id: string;
  label: string;
  language: string;
  route: string;
  duration: string;
  audioSrc: string;
  transcript: string;
  englishMeaning: string;
  fields: Array<{ label: string; value: string }>;
  bars: number[];
}

const formatTime = (sec: number) => {
  if (!Number.isFinite(sec) || sec < 0) return "0:00";
  const whole = Math.floor(sec);
  const mins = Math.floor(whole / 60);
  const rem = whole % 60;
  return `${mins}:${rem.toString().padStart(2, "0")}`;
};

const VOICE_SAMPLES: VoiceSample[] = [
  {
    id: "hinglish",
    label: "Hinglish note",
    language: "Hinglish · Auto-detected",
    route: "Mumbai → Sharjah",
    duration: "0:07",
    audioSrc: "/audio/hinglish.mp3",
    transcript:
      "Bhaiya, 600 white linen kurtas chahiye, 300 M aur 300 L, plain collar, next Friday tak dispatch ho sakta hai kya?",
    englishMeaning:
      "Need 600 white linen kurtas, 300 M and 300 L, plain collar. Can you dispatch by next Friday?",
    fields: [
      { label: "Product", value: "Linen kurta · Plain collar" },
      { label: "Colour & split", value: "White · 300 M, 300 L" },
      { label: "Deadline", value: "Next Friday (buyer timezone)" },
      { label: "Missing check", value: "Shipping address requested" },
    ],
    bars: [
      24, 48, 72, 40, 88, 62, 34, 78, 94, 52, 68, 44, 84, 58, 30, 76, 64, 42,
      86, 54, 36, 70, 50, 28,
    ],
  },
  {
    id: "hindi",
    label: "Hindi note",
    language: "Hindi · Auto-detected",
    route: "Domestic bulk order",
    duration: "0:06",
    audioSrc: "/audio/hindi.mp3",
    transcript:
      "Humein do hazaar safed cotton cap chahiye, embroidered logo ke saath. Payment terms bata dijiye.",
    englishMeaning:
      "We need 2,000 white cotton caps with an embroidered logo. Please share your payment terms.",
    fields: [
      { label: "Product", value: "Cotton cap · Embroidered logo" },
      { label: "Colour & qty", value: "White · 2,000 pcs" },
      { label: "Policy lookup", value: "Payment_Terms_v2.pdf matched" },
      { label: "Missing check", value: "Logo artwork file needed" },
    ],
    bars: [
      18, 56, 84, 62, 32, 74, 92, 46, 60, 80, 38, 68, 90, 52, 40, 72, 58, 34,
      82, 48, 26, 54, 36, 22,
    ],
  },
  {
    id: "english",
    label: "Follow-up update",
    language: "English · Auto-detected",
    route: "London repeat buyer",
    duration: "0:07",
    audioSrc: "/audio/english.mp3",
    transcript:
      "Quick note: add two hundred extra medium hoodies in stone grey to our open quote, same packing as last month.",
    englishMeaning:
      "Update existing quote: +200 Medium stone-grey hoodies, keeping previous packing specification.",
    fields: [
      { label: "Change", value: "+200 pcs · Size M" },
      { label: "Product", value: "Stone-grey hoodie" },
      { label: "Packing note", value: "Copied from prior order" },
      { label: "Approval state", value: "Prior sign-off reset automatically" },
    ],
    bars: [
      30, 62, 44, 78, 54, 88, 68, 42, 72, 96, 58, 36, 64, 82, 46, 70, 50, 34,
      60, 40, 28, 48, 32, 20,
    ],
  },
];

const SMOOTH_EASE: [number, number, number, number] = [0.22, 1, 0.36, 1];
const clamp = (v: number, lo = 0, hi = 1) => Math.min(hi, Math.max(lo, v));
const smoothstep = (t: number) => {
  const c = clamp(t);
  return c * c * (3 - 2 * c);
};

interface VoiceCardContentProps {
  sample: VoiceSample;
  playing: boolean;
  progress: number;
  timeText: string;
  onTogglePlay: () => void;
  onSeek: (ratio: number) => void;
}

function VoiceCardContent({
  sample,
  playing,
  progress,
  timeText,
  onTogglePlay,
  onSeek,
}: VoiceCardContentProps) {
  const handleWaveClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const rect = e.currentTarget.getBoundingClientRect();
    if (rect.width <= 0) return;
    onSeek(clamp((e.clientX - rect.left) / rect.width, 0, 1));
  };

  return (
    <div className="relative overflow-hidden rounded-3xl border border-white/[0.14] bg-[linear-gradient(180deg,rgba(14,14,18,0.96)_0%,rgba(6,6,9,0.98)_100%)] shadow-[inset_0_1px_0_rgba(255,255,255,0.12),0_32px_90px_-24px_rgba(0,0,0,0.95)]">
      {/* Subtle monochrome top highlight */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-12 -top-16 h-32 rounded-full bg-white/[0.045] blur-3xl"
      />

      <div className="relative z-10 border-b border-white/[0.08] p-4 sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-2 sm:gap-4">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={onTogglePlay}
              aria-label={
                playing
                  ? `Pause ${sample.label} audio`
                  : `Play ${sample.label} audio`
              }
              className="inline-flex size-11 shrink-0 items-center justify-center rounded-full bg-white text-black shadow-[0_8px_24px_-8px_rgba(255,255,255,0.45)] transition hover:bg-zinc-200"
            >
              {playing ? (
                <Pause className="size-4 fill-current" />
              ) : (
                <Play className="ml-0.5 size-4 fill-current" />
              )}
            </button>
            <div className="min-w-0">
              <div className="text-sm font-medium text-white">
                {sample.language}
              </div>
              <div className="text-xs text-zinc-500 tabular-nums">
                {timeText}
              </div>
            </div>
          </div>
          <span className="shrink-0 text-xs text-zinc-500">{sample.route}</span>
        </div>

        {/* Click-to-seek Monochrome Waveform Bars */}
        <div
          role="slider"
          aria-label={`Seek ${sample.label}`}
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={Math.round(progress * 100)}
          tabIndex={0}
          onClick={handleWaveClick}
          onKeyDown={(e) => {
            if (e.key === "ArrowRight") onSeek(clamp(progress + 0.1, 0, 1));
            if (e.key === "ArrowLeft") onSeek(clamp(progress - 0.1, 0, 1));
          }}
          className="mt-5 flex h-11 cursor-pointer items-center gap-1.5"
        >
          {sample.bars.map((height, idx) => {
            const filled = progress > 0 && idx / sample.bars.length < progress;
            return (
              <div
                key={`${sample.id}-${idx}`}
                className={`flex-1 rounded-full transition-colors duration-100 ${
                  filled ? "bg-white" : "bg-white/20"
                }`}
                style={{ height: `${height}%` }}
              />
            );
          })}
        </div>
      </div>

      <div className="relative z-10 p-4 sm:p-6">
        <p className="text-xs font-medium text-zinc-500">Transcript</p>
        <p className="mt-2 text-[15px] leading-relaxed text-zinc-100 sm:text-[17px]">
          “{sample.transcript}”
        </p>
        <p className="mt-2 text-xs leading-relaxed text-zinc-500 sm:text-[13px]">
          Meaning: {sample.englishMeaning}
        </p>

        <div className="mt-5 divide-y divide-white/[0.06] border-t border-white/[0.08]">
          {sample.fields.map((field) => (
            <div
              key={field.label}
              className="flex flex-col items-start gap-0.5 py-2.5 text-sm sm:flex-row sm:items-center sm:justify-between sm:gap-4"
            >
              <span className="text-xs text-zinc-500 sm:text-sm">{field.label}</span>
              <span className="font-medium text-zinc-100 sm:text-right">
                {field.value}
              </span>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

interface ScrollVoiceCardProps {
  sample: VoiceSample;
  index: number;
  activeFloat: MotionValue<number>;
  reducedMotion: boolean;
  playing: boolean;
  progress: number;
  timeText: string;
  onTogglePlay: () => void;
  onSeek: (ratio: number) => void;
}

/**
 * Single voice-note card rising slowly inward from the bottom right with
 * progressive bottom-up unmasking, blur-to-focus settle, and upward dissolve.
 */
function ScrollVoiceCard({
  sample,
  index,
  activeFloat,
  reducedMotion,
  playing,
  progress,
  timeText,
  onTogglePlay,
  onSeek,
}: ScrollVoiceCardProps) {
  // d > 0: approaching slowly from bottom right | d = 0: active | d < 0: vanishing upward
  const x = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d >= 0) return smoothstep(d) * 116;
    return -smoothstep(-d) * 28;
  });

  const y = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d >= 0) return Math.min(1.2, d) * 220;
    return Math.max(-1.2, d) * 175;
  });

  const rotate = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d >= 0) return smoothstep(d) * 2.4;
    return -smoothstep(-d) * 1.1;
  });

  const scale = useTransform(activeFloat, (af) => {
    const ad = Math.abs(index - af);
    return 1 - Math.min(1, ad) * 0.075;
  });

  const opacity = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d >= 0) return smoothstep(1 - d / 0.92);
    return smoothstep(1 - -d / 0.78);
  });

  const filter = useTransform(activeFloat, (af) => {
    const ad = Math.abs(index - af);
    const px = Math.min(11, Math.max(0, (ad - 0.14) * 11.5));
    return `blur(${px.toFixed(2)}px)`;
  });

  // Slow bottom-up reveal mask as the card rises from the bottom-right mist
  const clipPath = useTransform(activeFloat, (af) => {
    const d = index - af;
    if (d <= 0) return "inset(0% 0% 0% 0% round 24px)";
    const bottomCut = smoothstep(d / 0.95) * 46;
    return `inset(0% 0% ${bottomCut.toFixed(2)}% 0% round 24px)`;
  });

  const pointerEvents = useTransform(activeFloat, (af) =>
    Math.abs(index - af) < 0.42 ? "auto" : "none",
  );

  const zIndex = useTransform(activeFloat, (af) =>
    Math.round(20 - Math.abs(index - af) * 10),
  );

  return (
    <motion.div
      data-voice-card={sample.id}
      style={
        reducedMotion
          ? { opacity: index === 0 ? 1 : 0, pointerEvents: index === 0 ? "auto" : "none" }
          : { x, y, rotate, scale, opacity, filter, clipPath, pointerEvents, zIndex }
      }
      className="absolute inset-x-0 top-1/2 -translate-y-1/2 will-change-transform"
    >
      <VoiceCardContent
        sample={sample}
        playing={playing}
        progress={progress}
        timeText={timeText}
        onTogglePlay={onTogglePlay}
        onSeek={onSeek}
      />
    </motion.div>
  );
}

/**
 * Slow scroll-driven multilingual voice intake showcase:
 * - Left column holds title, description, and a progressively stacking list
 *   that reveals each note as its card arrives (clicking any row scrolls back
 *   to restore that card).
 * - Right column brings each smoked-glass card slowly inward from the bottom
 *   right with a velvet bottom-edge blend and upward dissolve.
 */
export function VoiceIntakeSection() {
  const prefersReducedMotion = Boolean(useReducedMotion());
  const trackRef = useRef<HTMLElement | null>(null);
  const lockedIndexRef = useRef<number | null>(null);
  const lockTimerRef = useRef<number | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const [activeIndex, setActiveIndex] = useState(0);
  const [maxRevealed, setMaxRevealed] = useState(
    prefersReducedMotion ? VOICE_SAMPLES.length - 1 : 0,
  );
  const [activeClipId, setActiveClipId] = useState<string | null>(null);
  const [playingId, setPlayingId] = useState<string | null>(null);
  const [progress, setProgress] = useState<number>(0);
  const [currentTime, setCurrentTime] = useState<number>(0);
  const [clipDuration, setClipDuration] = useState<number>(0);

  const { scrollYProgress } = useScroll({
    target: trackRef,
    offset: ["start 64px", "end end"],
  });

  // Deliberately slow, weighted spring for silky card arrival and exit
  const smoothProgress = useSpring(scrollYProgress, {
    stiffness: 42,
    damping: 20,
    mass: 0.72,
    restDelta: 0.0005,
  });

  // Finish the last card at 0.78 so the section holds calmly for ~half a scroll before advancing
  const activeFloat = useTransform(
    smoothProgress,
    [0, 0.78, 1],
    [0, VOICE_SAMPLES.length - 1, VOICE_SAMPLES.length - 1],
  );

  const clearSelectionLock = () => {
    lockedIndexRef.current = null;
    if (lockTimerRef.current !== null) {
      window.clearTimeout(lockTimerRef.current);
      lockTimerRef.current = null;
    }
  };

  useMotionValueEvent(activeFloat, "change", (latest) => {
    if (prefersReducedMotion) return;

    if (lockedIndexRef.current !== null) {
      if (Math.abs(latest - lockedIndexRef.current) < 0.14) {
        clearSelectionLock();
      }
      return;
    }

    const rounded = Math.min(
      VOICE_SAMPLES.length - 1,
      Math.max(0, Math.round(latest)),
    );
    setActiveIndex((prev) => (prev === rounded ? prev : rounded));
    setMaxRevealed((prev) => (rounded > prev ? rounded : prev));
  });

  // Hand control straight back to scroll tracking if the user scrolls manually
  useEffect(() => {
    const release = () => clearSelectionLock();
    window.addEventListener("wheel", release, { passive: true });
    window.addEventListener("touchmove", release, { passive: true });
    return () => {
      window.removeEventListener("wheel", release);
      window.removeEventListener("touchmove", release);
      if (lockTimerRef.current !== null) {
        window.clearTimeout(lockTimerRef.current);
      }
    };
  }, []);

  const stopAudio = () => {
    const audio = audioRef.current;
    if (audio) {
      audio.pause();
      audio.currentTime = 0;
    }
    setActiveClipId(null);
    setPlayingId(null);
    setProgress(0);
    setCurrentTime(0);
  };

  useEffect(() => {
    const audio = audioRef.current;
    return () => {
      audio?.pause();
    };
  }, []);

  // Keep real waveform fill synced cleanly at 60fps while audio is playing
  useEffect(() => {
    if (!playingId) return;
    let raf = 0;
    const tick = () => {
      const audio = audioRef.current;
      if (audio && audio.duration > 0) {
        setProgress(clamp(audio.currentTime / audio.duration, 0, 1));
        setCurrentTime(audio.currentTime);
        setClipDuration(audio.duration);
      }
      if (audio && !audio.paused && !audio.ended) {
        raf = requestAnimationFrame(tick);
      }
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playingId]);

  const togglePlay = (sample: VoiceSample) => {
    const audio = audioRef.current;
    if (!audio) return;

    if (playingId === sample.id) {
      audio.pause();
      setPlayingId(null);
      return;
    }

    if (activeClipId !== sample.id) {
      audio.src = sample.audioSrc;
      audio.currentTime = 0;
      setActiveClipId(sample.id);
      setProgress(0);
      setCurrentTime(0);
      setClipDuration(0);
    }

    setPlayingId(sample.id);
    void audio.play().catch(() => {
      setPlayingId(null);
    });
  };

  const seekSample = (sample: VoiceSample, ratio: number) => {
    const audio = audioRef.current;
    if (!audio) return;

    if (activeClipId !== sample.id) {
      audio.src = sample.audioSrc;
      setActiveClipId(sample.id);
      setClipDuration(0);
    }

    if (Number.isFinite(audio.duration) && audio.duration > 0) {
      audio.currentTime = ratio * audio.duration;
      setCurrentTime(audio.currentTime);
    }
    setProgress(ratio);
  };

  const getTimeText = (sample: VoiceSample) => {
    const isCurrent = activeClipId === sample.id && (playingId === sample.id || progress > 0);
    if (!isCurrent) return `Voice note · ${sample.duration}`;
    const total = clipDuration > 0 ? formatTime(clipDuration) : sample.duration;
    return `${formatTime(currentTime)} / ${total}`;
  };

  function handleSelectIndex(index: number) {
    // Move the selected border immediately without waiting for the card/scroll to finish
    setActiveIndex(index);
    setMaxRevealed((prev) => (index > prev ? index : prev));
    stopAudio();

    if (prefersReducedMotion) return;

    const track = trackRef.current;
    if (!track) return;

    clearSelectionLock();
    lockedIndexRef.current = index;
    lockTimerRef.current = window.setTimeout(() => {
      clearSelectionLock();
    }, 1800);

    const headerOffset = 64;
    const trackTop = track.getBoundingClientRect().top + window.scrollY;
    const scrollable = Math.max(0, track.offsetHeight - (window.innerHeight - headerOffset));
    const ratio = (index / Math.max(1, VOICE_SAMPLES.length - 1)) * 0.78;
    const targetY = trackTop - headerOffset + ratio * scrollable;

    window.scrollTo({ top: targetY, behavior: "smooth" });
  }

  return (
    <section
      id="voice"
      ref={trackRef}
      className="relative scroll-mt-16 bg-black lg:h-[430vh]"
    >
      {/* Shared hidden HTML5 audio element streaming local MP3 voice notes */}
      <audio
        ref={audioRef}
        preload="none"
        onLoadedMetadata={(e) => setClipDuration(e.currentTarget.duration)}
        onEnded={() => {
          setPlayingId(null);
          setProgress(0);
          setCurrentTime(0);
        }}
      />
      {/* Desktop: Slow Sticky Scroll Stage */}
      <div className="hidden lg:sticky lg:top-16 lg:flex lg:min-h-[calc(100svh-4rem)] lg:items-center lg:overflow-hidden">
        <div className="mx-auto grid w-full max-w-7xl grid-cols-12 items-center gap-12 px-8 py-12">
          {/* Left: Title -> Description -> Progressively Stacking List */}
          <div className="col-span-5 flex flex-col justify-center">
            <h2 className="text-4xl leading-[1.12] font-semibold tracking-tight text-white xl:text-[42px]">
              Buyers Talk. QuoteKnit Writes the Spec.
            </h2>
            <p className="mt-5 max-w-md text-[15px] leading-relaxed text-zinc-400">
              Wholesale orders often arrive as hurried WhatsApp voice notes.
              English, Hindi, and Hinglish recordings are transcribed cleanly so
              your team never has to replay a clip three times to copy numbers.
            </p>

            {/* Stacked list reveals one note per card and stays clickable to jump back */}
            <div
              role="group"
              aria-label="Voice note samples"
              className="mt-8 min-h-[228px] space-y-3"
            >
              {VOICE_SAMPLES.map((item, idx) => {
                const isRevealed = idx <= maxRevealed;
                const isActive = idx === activeIndex;
                if (!isRevealed) return null;

                return (
                  <motion.button
                    key={item.id}
                    type="button"
                    data-voice-tab={item.id}
                    aria-pressed={isActive}
                    onClick={() => handleSelectIndex(idx)}
                    initial={
                      prefersReducedMotion
                        ? false
                        : { opacity: 0, y: 18, filter: "blur(6px)" }
                    }
                    animate={{
                      opacity: 1,
                      y: 0,
                      filter: "blur(0px)",
                    }}
                    transition={{ duration: 0.65, ease: SMOOTH_EASE }}
                    className={`relative flex w-full items-center justify-between overflow-hidden rounded-2xl px-5 py-4.5 text-left text-base transition-colors ${
                      isActive
                        ? "text-white"
                        : "border border-white/[0.08] bg-[#020203] text-zinc-400 hover:border-white/[0.18] hover:bg-[#060608] hover:text-zinc-100"
                    }`}
                  >
                    {isActive ? (
                      <motion.span
                        layoutId={
                          prefersReducedMotion ? undefined : "voice-active-pill"
                        }
                        transition={{
                          type: "spring",
                          stiffness: 240,
                          damping: 28,
                        }}
                        className="absolute inset-0 rounded-2xl border border-white/[0.26] bg-[#070709] shadow-[inset_0_1px_0_rgba(255,255,255,0.14),0_16px_40px_-16px_rgba(0,0,0,0.95)]"
                      />
                    ) : null}
                    <span className="relative z-10 inline-flex items-center gap-3.5">
                      <VoiceColorIcon className="size-5 shrink-0" />
                      <span className={isActive ? "font-medium text-white" : ""}>
                        {item.label}
                      </span>
                    </span>
                    <span
                      className={`relative z-10 text-[13px] ${
                        isActive ? "text-zinc-300" : "text-zinc-500"
                      }`}
                    >
                      {item.route}
                    </span>
                  </motion.button>
                );
              })}
            </div>
          </div>

          {/* Right: Blended Bottom-Right Rising Card Stage */}
          <div className="relative col-span-7 flex h-[640px] items-center justify-center">
            <div
              aria-hidden="true"
              className="pointer-events-none absolute inset-x-10 top-1/2 h-64 -translate-y-1/2 rounded-full bg-white/[0.03] blur-3xl"
            />
            <div
              className="relative h-full w-full overflow-hidden"
              style={{
                maskImage:
                  "linear-gradient(to bottom, transparent 0%, black 10%, black 88%, transparent 100%)",
                WebkitMaskImage:
                  "linear-gradient(to bottom, transparent 0%, black 10%, black 88%, transparent 100%)",
              }}
            >
              {VOICE_SAMPLES.map((item, idx) => (
                <ScrollVoiceCard
                  key={item.id}
                  sample={item}
                  index={idx}
                  activeFloat={activeFloat}
                  reducedMotion={prefersReducedMotion}
                  playing={playingId === item.id}
                  progress={activeClipId === item.id ? progress : 0}
                  timeText={getTimeText(item)}
                  onTogglePlay={() => togglePlay(item)}
                  onSeek={(ratio) => seekSample(item, ratio)}
                />
              ))}

              {/* Soft velvet bottom fade so entering cards melt cleanly out of black */}
              <div
                aria-hidden="true"
                className="pointer-events-none absolute inset-x-0 bottom-0 z-30 h-16 bg-gradient-to-t from-black via-black/60 to-transparent"
              />
            </div>
          </div>
        </div>
      </div>

      {/* Mobile & Tablet: Vertical Bottom-Right Reveal Stack */}
      <div className="mx-auto max-w-2xl px-4 py-16 sm:px-6 lg:hidden">
        <h2 className="text-3xl font-semibold tracking-tight text-white">
          Buyers Talk. QuoteKnit Writes the Spec.
        </h2>
        <p className="mt-4 text-sm leading-relaxed text-zinc-400">
          Wholesale orders often arrive as hurried WhatsApp voice notes.
          English, Hindi, and Hinglish recordings are transcribed cleanly so
          your team never has to replay a clip three times to copy numbers.
        </p>

        <div className="mt-8 space-y-6">
          {VOICE_SAMPLES.map((item) => (
            <motion.div
              key={item.id}
              initial={
                prefersReducedMotion
                  ? false
                  : { opacity: 0, y: 20 }
              }
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: "some" }}
              transition={{ duration: 0.48, ease: SMOOTH_EASE }}
            >
              <VoiceCardContent
                sample={item}
                playing={playingId === item.id}
                progress={activeClipId === item.id ? progress : 0}
                timeText={getTimeText(item)}
                onTogglePlay={() => togglePlay(item)}
                onSeek={(ratio) => seekSample(item, ratio)}
              />
            </motion.div>
          ))}
        </div>
      </div>
    </section>
  );
}

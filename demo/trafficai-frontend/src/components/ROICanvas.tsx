import { useEffect, useRef, useState } from "react";
import { RotateCcw, Trash2 } from "lucide-react";
import type { Detection } from "../types/api";

export type Point = { x: number; y: number };
type Props = { src: string; onChange: (points: Point[]) => void; mediaType?: "image" | "video"; detections?: Detection[]; showDetections?: boolean; disabled?: boolean };
type ImageRect = { left: number; top: number; width: number; height: number };

export default function ROICanvas({ src, onChange, mediaType = "image", detections = [], showDetections = false, disabled = false }: Props) {
  const stageRef = useRef<HTMLDivElement>(null);
  const imageRef = useRef<HTMLImageElement>(null);
  const [videoFrame, setVideoFrame] = useState("");
  const [points, setPoints] = useState<Point[]>([]);
  const [imageSize, setImageSize] = useState({ width: 1, height: 1 });
  const [imageRect, setImageRect] = useState<ImageRect>({ left: 0, top: 0, width: 1, height: 1 });

  // onChange referansı değişse bile noktalar gerçekten değişmedikçe üst bileşeni tekrar tetikleme (F01).
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;
  const lastNotifiedRef = useRef<string>("[]");

  useEffect(() => {
    const serialized = JSON.stringify(points);
    if (serialized !== lastNotifiedRef.current) {
      lastNotifiedRef.current = serialized;
      onChangeRef.current(points);
    }
  }, [points]);

  useEffect(() => { setPoints([]); setVideoFrame(""); }, [src, mediaType]);

  useEffect(() => {
    if (mediaType !== "video" || !src) return;
    const video = document.createElement("video");
    video.muted = true;
    video.preload = "auto";
    video.src = src;
    const capture = () => {
      const canvas = document.createElement("canvas");
      canvas.width = video.videoWidth;
      canvas.height = video.videoHeight;
      const context = canvas.getContext("2d");
      if (context && canvas.width && canvas.height) {
        context.drawImage(video, 0, 0);
        setVideoFrame(canvas.toDataURL("image/jpeg", 0.9));
      }
    };
    video.addEventListener("loadeddata", capture, { once: true });
    video.load();
    return () => {
      video.removeEventListener("loadeddata", capture);
      video.pause();
      video.removeAttribute("src");
      video.load();
    };
  }, [mediaType, src]);

  const measureImage = () => {
    const stage = stageRef.current;
    const image = imageRef.current;
    if (!stage || !image || !image.naturalWidth || !image.naturalHeight) return;
    const stageWidth = stage.clientWidth;
    const stageHeight = stage.clientHeight;
    const scale = Math.min(stageWidth / image.naturalWidth, stageHeight / image.naturalHeight);
    const width = image.naturalWidth * scale;
    const height = image.naturalHeight * scale;
    setImageSize({ width: image.naturalWidth, height: image.naturalHeight });
    setImageRect({ left: (stageWidth - width) / 2, top: (stageHeight - height) / 2, width, height });
  };

  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) return;
    const observer = new ResizeObserver(measureImage);
    observer.observe(stage);
    window.addEventListener("resize", measureImage);
    return () => { observer.disconnect(); window.removeEventListener("resize", measureImage); };
  }, [videoFrame, src]);

  const addPoint = (event: React.MouseEvent<HTMLDivElement>) => {
    if (disabled) return;
    const rect = event.currentTarget.getBoundingClientRect();
    const x = event.clientX - rect.left - imageRect.left;
    const y = event.clientY - rect.top - imageRect.top;
    if (x < 0 || y < 0 || x > imageRect.width || y > imageRect.height) return;
    setPoints(old => [...old, { x: x / imageRect.width, y: y / imageRect.height }]);
  };
  const polygon = points.map(p => `${p.x * imageSize.width},${p.y * imageSize.height}`).join(" ");

  return <div className="roi-wrap">
    <div className={`roi-toolbar${disabled ? " roi-disabled" : ""}`}><span><span className="tiny-live"/> {mediaType === "video" ? "Video karesi üzerinde alan seçimi" : "Analiz alanı seçimi"}</span><div><button className="icon-button" disabled={disabled} onClick={() => setPoints([])} title="Temizle"><Trash2 size={15}/></button><button className="icon-button" disabled={disabled} onClick={() => setPoints(p => p.slice(0, -1))} title="Geri al"><RotateCcw size={15}/></button></div></div>
    <div className={`roi-stage${disabled ? " roi-stage-locked" : ""}`} ref={stageRef} onClick={addPoint} aria-disabled={disabled}>
      <img ref={imageRef} src={mediaType === "video" ? (videoFrame || undefined) : src} alt={mediaType === "video" ? "Videodan alınan analiz karesi" : "Analiz edilecek yol"} onLoad={measureImage} />
      <svg className="roi-overlay" style={{ left: imageRect.left, top: imageRect.top, width: imageRect.width, height: imageRect.height }} viewBox={`0 0 ${imageSize.width} ${imageSize.height}`} preserveAspectRatio="none">
        {showDetections && detections.map((d, i) => <g key={`d-${i}`}><rect x={d.bbox.x * imageSize.width} y={d.bbox.y * imageSize.height} width={d.bbox.w * imageSize.width} height={d.bbox.h * imageSize.height} fill="rgba(228, 150, 85, 0.14)" stroke="#E49655" strokeWidth="2.2" vectorEffect="non-scaling-stroke"/><text x={d.bbox.x * imageSize.width} y={Math.max(12, d.bbox.y * imageSize.height - 4)} fill="#FBF4E8" stroke="#1B110E" strokeWidth="3" paintOrder="stroke" fontSize="11" fontWeight="700">{d.label}{d.confidence == null ? "" : ` %${Math.round(d.confidence * 100)}`}</text></g>)}
        {points.length >= 3 && <polygon points={polygon} fill="rgba(166, 28, 20, 0.20)" stroke="#A61C14" strokeWidth="2.5" vectorEffect="non-scaling-stroke"/>}
        {points.map((p, i) => <circle key={i} cx={p.x * imageSize.width} cy={p.y * imageSize.height} r="5.5" fill="#E49655" stroke="#211612" strokeWidth="2" vectorEffect="non-scaling-stroke"/>)}
      </svg>
      {disabled && <div className="roi-hint roi-lock-hint">Analiz sürerken alan seçimi kilitlendi</div>}
      {points.length === 0 && !showDetections && !disabled && <div className="roi-hint">Analiz alanını belirlemek için görüntü üzerinde noktalara tıklayın</div>}
    </div>
    <div className="roi-footer"><span>{points.length} nokta seçildi · En az 3 nokta gerekli</span><span className={points.length >= 3 ? "text-green" : "text-muted"}>{points.length >= 3 ? "Alan hazır" : "Alan tamamlanmadı"}</span></div>
  </div>;
}

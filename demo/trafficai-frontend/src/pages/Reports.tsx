import { BarChart3, Download, FileText } from "lucide-react";
import PageHeader from "../components/PageHeader";
export default function Reports() {
  return <><PageHeader eyebrow="VERİ VE RAPORLAMA" title="Analiz raporları" description="Analiz çıktılarınızı ve performans metriklerinizi tek noktadan takip edin."/><div className="panel report-empty"><div className="empty-orbit"><BarChart3 size={27}/></div><h3>Henüz rapor kaydı bulunmuyor</h3><p>Fotoğraf ve video analizleri tamamlandıkça raporlar burada listelenecek. Backend şu anda kalıcı analiz geçmişi endpoint'i sunmuyor.</p><span className="pill pill-amber"><FileText size={13}/> Geçmiş kayıt altyapısı bekleniyor</span></div></>;
}
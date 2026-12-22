import { AccessDenied } from "@/components/AccessDenied";
import { verifySession } from "@/lib/dal";
import { AdminCertificateList } from "@/components/AdminCertificateList";

export default async function AdminCertificatesPage() {
  const user = await verifySession("/admin/certificates");
  if (user.role !== "admin") return <AccessDenied />;
  return <main className="mx-auto max-w-4xl space-y-5"><header><p className="text-sm font-bold uppercase tracking-widest text-red-700">Администрирование</p><h1 className="mt-1 text-3xl font-black">Сертификаты</h1><p className="mt-2 text-zinc-600">Просматривайте выдачу и при необходимости отзывает сертификат.</p></header><AdminCertificateList /></main>;
}

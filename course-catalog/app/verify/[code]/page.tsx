import CertificateVerificationPage from "@/components/CertificateVerificationPage";

export default function Page({ params }: { params: Promise<{ code: string }> }) {
  return <CertificateVerificationPage params={params} />;
}

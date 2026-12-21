import { LoginForm } from "@/components/LoginForm";
export default async function LoginPage({ searchParams }: { searchParams: Promise<{ next?: string; expired?: string }> }) {
  const params = await searchParams;
  return <LoginForm nextPath={params.next ?? "/account"} expired={params.expired === "1"} />;
}

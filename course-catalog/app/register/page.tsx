import { RegisterForm } from "@/components/RegisterForm";
import { redirectAuthenticated } from "@/lib/dal";

export default async function RegisterPage() {
  await redirectAuthenticated();
  return <RegisterForm />;
}

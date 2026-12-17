import { Dashboard } from "@/features/admin/dashboard";
import { Protected } from "@/features/auth/account";
export default function Admin() {
  return (
    <Protected hint="Sign in with an administrator account.">
      <Dashboard />
    </Protected>
  );
}

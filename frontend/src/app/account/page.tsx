import { Profile, Protected } from "@/features/auth/account";
export default function Account() {
  return (
    <Protected hint="Access your orders and manage your account.">
      <Profile />
    </Protected>
  );
}

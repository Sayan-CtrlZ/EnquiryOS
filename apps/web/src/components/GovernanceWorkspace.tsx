import { useCallback, useEffect, useState } from "react";
import { AlertCircle, RefreshCw, ShieldCheck, UserPlus } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  ApiRequestError,
  createAdminUser,
  fetchAdminUsers,
  fetchAuditEvents,
  fetchPolicies,
  fetchTenantRates,
  updateAdminUser,
  updatePolicies,
} from "../services/api";
import type {
  AdminStaffMember,
  AuditEventRecord,
  AuthSessionResponse,
  OrganisationPolicyResponse,
  StaffRole,
  TenantRateRecord,
} from "../types/enquiry";

interface GovernanceWorkspaceProps {
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

export function GovernanceWorkspace({
  session,
  onAuthInvalid,
}: GovernanceWorkspaceProps) {
  const isAdmin = session.membership.role === "admin";
  const canReadAudit = session.capabilities.includes("audit:read");

  const [staff, setStaff] = useState<AdminStaffMember[]>([]);
  const [policies, setPolicies] = useState<OrganisationPolicyResponse | null>(null);
  const [rates, setRates] = useState<TenantRateRecord[]>([]);
  const [events, setEvents] = useState<AuditEventRecord[]>([]);

  const [newEmail, setNewEmail] = useState<string>("");
  const [newName, setNewName] = useState<string>("");
  const [newPassword, setNewPassword] = useState<string>("");
  const [newRole, setNewRole] = useState<StaffRole>("sales_rep");
  const [retentionDays, setRetentionDays] = useState<string>("365");

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);

  const loadData = useCallback(async () => {
    setErrorMsg(null);
    try {
      const ratePromise = fetchTenantRates();
      const auditPromise = canReadAudit ? fetchAuditEvents() : Promise.resolve([]);
      const adminUsersPromise = isAdmin ? fetchAdminUsers() : Promise.resolve([]);
      const policiesPromise = isAdmin ? fetchPolicies() : Promise.resolve(null);

      const [ratesData, auditData, staffData, policyData] = await Promise.all([
        ratePromise,
        auditPromise,
        adminUsersPromise,
        policiesPromise,
      ]);
      setRates(ratesData);
      setEvents(auditData);
      setStaff(staffData);
      setPolicies(policyData);
      if (policyData) {
        setRetentionDays(String(policyData.retention_days));
      }
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Failed to load governance data.");
    }
  }, [canReadAudit, isAdmin, onAuthInvalid]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  async function handleInviteStaff(e: React.FormEvent) {
    e.preventDefault();
    setIsBusy(true);
    setErrorMsg(null);
    try {
      await createAdminUser({
        email: newEmail,
        full_name: newName,
        password: newPassword,
        role: newRole,
      });
      setNewEmail("");
      setNewName("");
      setNewPassword("");
      await loadData();
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Could not add staff user.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleToggleUser(member: AdminStaffMember, updates: {
    is_active?: boolean;
    can_approve_quotes?: boolean;
    role?: StaffRole;
  }) {
    setIsBusy(true);
    setErrorMsg(null);
    try {
      await updateAdminUser(member.id, updates);
      await loadData();
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Could not update user.");
    } finally {
      setIsBusy(false);
    }
  }

  async function handleSavePolicies() {
    const parsedDays = Number.parseInt(retentionDays, 10);
    if (Number.isNaN(parsedDays) || parsedDays < 7) {
      setErrorMsg("Retention days must be at least 7.");
      return;
    }
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const updated = await updatePolicies({ retention_days: parsedDays });
      setPolicies(updated);
      await loadData();
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        onAuthInvalid();
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Failed to save policies.");
    } finally {
      setIsBusy(false);
    }
  }

  return (
    <div className="grid w-full flex-1 grid-cols-1 lg:grid-cols-12">
      {/* Left Pane: Staff Access, Policies & Approved Tenant Rates */}
      <section className="flex flex-col gap-6 border-b p-5 lg:col-span-5 lg:border-r lg:border-b-0 lg:p-8">
        <div className="flex items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-foreground">
              Workspace Access & Policies
            </h2>
            <p className="text-xs text-muted-foreground">
              {session.organisation.name} · Role: {session.membership.role}
            </p>
          </div>
          <Button type="button" size="icon-sm" variant="outline" onClick={() => void loadData()}>
            <RefreshCw className="h-3.5 w-3.5" />
          </Button>
        </div>

        {errorMsg ? (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle className="text-xs font-semibold">Error</AlertTitle>
            <AlertDescription className="text-xs">{errorMsg}</AlertDescription>
          </Alert>
        ) : null}

        {isAdmin ? (
          <>
            <div className="space-y-3 border-t pt-5">
              <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                Staff Accounts ({staff.length})
              </h3>
              <div className="space-y-2">
                {staff.map((m) => (
                  <div key={m.id} className="space-y-2 rounded-xl border p-3.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <p className="font-medium text-foreground">{m.full_name}</p>
                        <p className="font-mono-tabular text-muted-foreground">{m.email}</p>
                      </div>
                      <Badge variant={m.is_active ? "default" : "secondary"}>
                        {m.is_active ? m.role : "disabled"}
                      </Badge>
                    </div>
                    <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                      <label className="flex items-center gap-2 text-muted-foreground">
                        <Checkbox
                          checked={m.can_approve_quotes}
                          disabled={m.role === "sales_rep" || isBusy}
                          onCheckedChange={(checked) =>
                            void handleToggleUser(m, { can_approve_quotes: checked === true })
                          }
                        />
                        <span>Can approve quotes</span>
                      </label>
                      {m.id !== session.user.id ? (
                        <Button
                          type="button"
                          size="xs"
                          variant={m.is_active ? "outline" : "default"}
                          disabled={isBusy}
                          onClick={() =>
                            void handleToggleUser(m, { is_active: !m.is_active })
                          }
                        >
                          {m.is_active ? "Disable Account" : "Re-enable"}
                        </Button>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            <form onSubmit={(e) => void handleInviteStaff(e)} className="space-y-3 border-t pt-5">
              <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                <UserPlus className="h-3.5 w-3.5" />
                <span>Add Staff Member</span>
              </h3>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <Input
                  placeholder="Full name"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  required
                />
                <Input
                  type="email"
                  placeholder="Email address"
                  value={newEmail}
                  onChange={(e) => setNewEmail(e.target.value)}
                  required
                />
                <Input
                  type="password"
                  placeholder="Temporary password (8+ chars)"
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  required
                />
                <Select value={newRole} onValueChange={(v) => setNewRole(v as StaffRole)}>
                  <SelectTrigger className="w-full text-xs">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value="sales_rep" className="text-xs">Sales Rep</SelectItem>
                    <SelectItem value="approver" className="text-xs">Approver</SelectItem>
                    <SelectItem value="admin" className="text-xs">Administrator</SelectItem>
                  </SelectContent>
                </Select>
              </div>
              <Button type="submit" size="sm" disabled={isBusy}>
                Create Staff Account
              </Button>
            </form>

            {policies ? (
              <div className="space-y-3 border-t pt-5">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Retention Policy
                </h3>
                <div className="flex items-end gap-3">
                  <div className="flex-1 space-y-1.5">
                    <Label htmlFor="retention-days" className="text-xs text-muted-foreground">
                      Retention Days
                    </Label>
                    <Input
                      id="retention-days"
                      type="number"
                      value={retentionDays}
                      onChange={(e) => setRetentionDays(e.target.value)}
                      className="font-mono-tabular"
                    />
                  </div>
                  <Button type="button" size="sm" variant="outline" disabled={isBusy} onClick={() => void handleSavePolicies()}>
                    Save Policy
                  </Button>
                </div>
              </div>
            ) : null}
          </>
        ) : (
          <div className="rounded-xl border p-4 text-xs text-muted-foreground">
            Staff management and policy controls require Administrator privileges.
          </div>
        )}

        <div className="space-y-2 border-t pt-5">
          <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
            Tenant Approved Rates ({rates.length})
          </h3>
          <div className="max-h-56 overflow-auto rounded-xl border">
            <Table className="text-xs">
              <TableHeader className="bg-muted/40">
                <TableRow>
                  <TableHead className="px-3">SKU</TableHead>
                  <TableHead className="px-3">Size</TableHead>
                  <TableHead className="px-3">Rate</TableHead>
                  <TableHead className="px-3">Version</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {rates.slice(0, 12).map((r) => (
                  <TableRow key={r.id}>
                    <TableCell className="font-mono-tabular px-3">{r.sku}</TableCell>
                    <TableCell className="px-3">{r.size}</TableCell>
                    <TableCell className="font-mono-tabular px-3">
                      {r.currency} {r.unit_rate}
                    </TableCell>
                    <TableCell className="font-mono-tabular px-3 text-muted-foreground">
                      {r.rate_version}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </div>
        </div>
      </section>

      {/* Right Pane: Restricted Audit Trail */}
      <section className="flex flex-col gap-4 p-5 lg:col-span-7 lg:p-8">
        <div className="flex items-center justify-between border-b pb-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-foreground" />
            <h2 className="text-sm font-semibold text-foreground">
              Restricted Audit Trail ({events.length})
            </h2>
          </div>
          <span className="text-xs text-muted-foreground">
            Redacted diffs only · No credentials or raw messages
          </span>
        </div>

        <div className="overflow-hidden rounded-xl border">
          <Table className="text-xs">
            <TableHeader className="bg-muted/40">
              <TableRow>
                <TableHead className="px-3">Time</TableHead>
                <TableHead className="px-3">Event</TableHead>
                <TableHead className="px-3">Actor</TableHead>
                <TableHead className="px-3">Redacted Diff</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {events.map((ev) => (
                <TableRow key={ev.id}>
                  <TableCell className="font-mono-tabular px-3 whitespace-nowrap text-muted-foreground">
                    {new Date(ev.created_at).toLocaleTimeString()}
                  </TableCell>
                  <TableCell className="font-mono-tabular px-3 font-medium">
                    {ev.event_type}
                  </TableCell>
                  <TableCell className="px-3 text-muted-foreground">
                    {ev.actor_role}
                  </TableCell>
                  <TableCell className="font-mono-tabular max-w-md truncate px-3 text-muted-foreground">
                    {ev.diff_summary ? JSON.stringify(ev.diff_summary) : "—"}
                  </TableCell>
                </TableRow>
              ))}
              {events.length === 0 ? (
                <TableRow>
                  <TableCell colSpan={4} className="px-3 py-8 text-center text-muted-foreground">
                    No audit events recorded yet.
                  </TableCell>
                </TableRow>
              ) : null}
            </TableBody>
          </Table>
        </div>
      </section>
    </div>
  );
}

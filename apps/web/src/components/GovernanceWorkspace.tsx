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
  fetchChannelsStatus,
  fetchPolicies,
  fetchTenantRates,
  updateAdminUser,
  updatePolicies,
} from "../services/api";
import {
  GovernanceAuditSkeleton,
  GovernanceLeftSkeleton,
} from "./WorkspaceSkeletons";
import {
  getCachedEntry,
  getFetchPlan,
  getScope,
  setCachedEntry,
} from "../services/workspaceCache";
import type {
  AdminStaffMember,
  AuditEventRecord,
  AuthSessionResponse,
  ChannelsStatusResponse,
  OrganisationPolicyResponse,
  StaffRole,
  TenantRateRecord,
} from "../types/enquiry";

const ALL_CONFIGURABLE_FIELDS: Array<{ key: string; label: string }> = [
  { key: "product", label: "Product" },
  { key: "colour", label: "Colour" },
  { key: "material", label: "Material" },
  { key: "gsm", label: "GSM" },
  { key: "quantities_by_size", label: "Size split" },
  { key: "printing_choice", label: "Printing" },
  { key: "destination", label: "Destination" },
  { key: "deadline_date", label: "Deadline" },
];

const WEEKDAY_LABELS: Array<{ day: number; label: string }> = [
  { day: 0, label: "Mon" },
  { day: 1, label: "Tue" },
  { day: 2, label: "Wed" },
  { day: 3, label: "Thu" },
  { day: 4, label: "Fri" },
  { day: 5, label: "Sat" },
  { day: 6, label: "Sun" },
];

interface GovernanceWorkspaceProps {
  session: AuthSessionResponse;
  onAuthInvalid: () => void;
}

interface GovernanceBundle {
  rates: TenantRateRecord[];
  channelsStatus: ChannelsStatusResponse | null;
  events: AuditEventRecord[];
  staff: AdminStaffMember[];
  policies: OrganisationPolicyResponse | null;
}

export function GovernanceWorkspace({
  session,
  onAuthInvalid,
}: GovernanceWorkspaceProps) {
  const scope = getScope(session);
  const isAdmin = session.membership.role === "admin";
  const canReadAudit = session.capabilities.includes("audit:read");
  const cacheKey = `governance:${isAdmin ? "admin" : "auditor"}:${canReadAudit ? "1" : "0"}`;
  const initialBundle =
    getCachedEntry<GovernanceBundle>(scope, cacheKey, { allowBrowser: "none" })?.data ?? null;

  const [staff, setStaff] = useState<AdminStaffMember[]>(() => initialBundle?.staff ?? []);
  const [policies, setPolicies] = useState<OrganisationPolicyResponse | null>(
    () => initialBundle?.policies ?? null,
  );
  const [channelsStatus, setChannelsStatus] = useState<ChannelsStatusResponse | null>(
    () => initialBundle?.channelsStatus ?? null,
  );
  const [rates, setRates] = useState<TenantRateRecord[]>(() => initialBundle?.rates ?? []);
  const [events, setEvents] = useState<AuditEventRecord[]>(() => initialBundle?.events ?? []);

  const [newEmail, setNewEmail] = useState<string>("");
  const [newName, setNewName] = useState<string>("");
  const [newPassword, setNewPassword] = useState<string>("");
  const [newRole, setNewRole] = useState<StaffRole>("sales_rep");
  const [retentionDays, setRetentionDays] = useState<string>(
    () => (initialBundle?.policies ? String(initialBundle.policies.retention_days) : "365"),
  );
  const [reminderDays, setReminderDays] = useState<string>(
    () =>
      initialBundle?.policies
        ? String(initialBundle.policies.reminder_delay_business_days)
        : "2",
  );
  const [requiredFields, setRequiredFields] = useState<string[]>(
    () => initialBundle?.policies?.required_fields ?? [],
  );
  const [workingDays, setWorkingDays] = useState<number[]>(
    () => initialBundle?.policies?.working_days ?? [0, 1, 2, 3, 4],
  );

  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isBusy, setIsBusy] = useState<boolean>(false);
  const [isLoading, setIsLoading] = useState<boolean>(() => !initialBundle);

  const applyBundle = useCallback((bundle: GovernanceBundle) => {
    setRates(bundle.rates);
    setChannelsStatus(bundle.channelsStatus);
    setEvents(bundle.events);
    setStaff(bundle.staff);
    setPolicies(bundle.policies);
    if (bundle.policies) {
      setRetentionDays(String(bundle.policies.retention_days));
      setReminderDays(String(bundle.policies.reminder_delay_business_days));
      setRequiredFields(bundle.policies.required_fields);
      setWorkingDays(bundle.policies.working_days);
    }
  }, []);

  const loadData = useCallback(
    async (force = false) => {
      const plan = getFetchPlan<GovernanceBundle>(scope, cacheKey, force, {
        allowBrowser: "none",
      });
      if (plan.cached) {
        applyBundle(plan.cached.data);
      }
      if (plan.skipNetwork) {
        setIsLoading(false);
        setErrorMsg(null);
        return;
      }

      if (!plan.silentBackground) {
        setIsLoading(true);
      }
      setErrorMsg(null);
      try {
        const ratePromise = fetchTenantRates();
        const channelsPromise = fetchChannelsStatus().catch(() => null);
        const auditPromise = canReadAudit ? fetchAuditEvents() : Promise.resolve([]);
        const adminUsersPromise = isAdmin ? fetchAdminUsers() : Promise.resolve([]);
        const policiesPromise = isAdmin ? fetchPolicies() : Promise.resolve(null);

        const [ratesData, chanData, auditData, staffData, policyData] = await Promise.all([
          ratePromise,
          channelsPromise,
          auditPromise,
          adminUsersPromise,
          policiesPromise,
        ]);
        const bundle: GovernanceBundle = {
          rates: ratesData,
          channelsStatus: chanData,
          events: auditData,
          staff: staffData,
          policies: policyData,
        };
        const newFp = setCachedEntry(scope, cacheKey, bundle, {
          persistBrowser: "none",
        });
        if (!plan.cached || newFp !== plan.cached.fingerprint || force) {
          applyBundle(bundle);
        }
      } catch (err) {
        if (err instanceof ApiRequestError && err.status === 401) {
          onAuthInvalid();
          return;
        }
        if (!plan.cached) {
          setErrorMsg(err instanceof Error ? err.message : "Failed to load governance data.");
        }
      } finally {
        setIsLoading(false);
      }
    },
    [applyBundle, cacheKey, canReadAudit, isAdmin, onAuthInvalid, scope],
  );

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
      await loadData(true);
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
      await loadData(true);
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
    const parsedReminder = Number.parseInt(reminderDays, 10);
    if (Number.isNaN(parsedDays) || parsedDays < 7) {
      setErrorMsg("Retention days must be at least 7.");
      return;
    }
    if (Number.isNaN(parsedReminder) || parsedReminder < 1 || parsedReminder > 30) {
      setErrorMsg("Reminder interval must be between 1 and 30 business days.");
      return;
    }
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const updated = await updatePolicies({
        retention_days: parsedDays,
        reminder_delay_business_days: parsedReminder,
        required_fields: requiredFields,
        working_days: workingDays,
      });
      setPolicies(updated);
      await loadData(true);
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
          <Button type="button" size="icon-sm" variant="outline" disabled={isLoading} onClick={() => void loadData(true)}>
            <RefreshCw className={`h-3.5 w-3.5 ${isLoading ? "animate-spin" : ""}`} />
          </Button>
        </div>

        {errorMsg ? (
          <Alert variant="destructive">
            <AlertCircle className="h-4 w-4" />
            <AlertTitle className="text-xs font-semibold">Error</AlertTitle>
            <AlertDescription className="text-xs">{errorMsg}</AlertDescription>
          </Alert>
        ) : null}

        {isLoading && rates.length === 0 && staff.length === 0 ? (
          <GovernanceLeftSkeleton />
        ) : (
          <>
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
              <div className="space-y-4 border-t pt-5">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Required Quote Fields & Follow-Up Calendar
                </h3>
                <div className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
                  {ALL_CONFIGURABLE_FIELDS.map((f) => {
                    const checked = requiredFields.includes(f.key);
                    return (
                      <label key={f.key} className="flex items-center gap-1.5 text-muted-foreground">
                        <Checkbox
                          checked={checked}
                          onCheckedChange={(v) => {
                            if (v === true) {
                              setRequiredFields((prev) => Array.from(new Set([...prev, f.key])));
                            } else {
                              setRequiredFields((prev) => prev.filter((x) => x !== f.key));
                            }
                          }}
                        />
                        <span>{f.label}</span>
                      </label>
                    );
                  })}
                </div>
                <div className="flex flex-wrap items-center gap-3 text-xs">
                  {WEEKDAY_LABELS.map((w) => {
                    const checked = workingDays.includes(w.day);
                    return (
                      <label key={w.day} className="flex items-center gap-1 text-muted-foreground">
                        <Checkbox
                          checked={checked}
                          onCheckedChange={(v) => {
                            if (v === true) {
                              setWorkingDays((prev) => Array.from(new Set([...prev, w.day])));
                            } else {
                              setWorkingDays((prev) => prev.filter((x) => x !== w.day));
                            }
                          }}
                        />
                        <span>{w.label}</span>
                      </label>
                    );
                  })}
                </div>
                <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                  <div className="space-y-1.5">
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
                  <div className="space-y-1.5">
                    <Label htmlFor="reminder-days" className="text-xs text-muted-foreground">
                      Reminder Business Days
                    </Label>
                    <Input
                      id="reminder-days"
                      type="number"
                      value={reminderDays}
                      onChange={(e) => setReminderDays(e.target.value)}
                      className="font-mono-tabular"
                    />
                  </div>
                  <div className="flex items-end">
                    <Button
                      type="button"
                      size="sm"
                      variant="outline"
                      disabled={isBusy}
                      className="w-full"
                      onClick={() => void handleSavePolicies()}
                    >
                      Save Policies
                    </Button>
                  </div>
                </div>
                <p className="text-[11px] text-muted-foreground">
                  Timezone: {policies.default_timezone} · Auto-send reminders: disabled in pilot ({String(policies.auto_send_reminders)})
                </p>
              </div>
            ) : null}

            {channelsStatus ? (
              <div className="space-y-2 border-t pt-5">
                <h3 className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                  Connector Health (Manual Queue: {channelsStatus.manual_queue_count})
                </h3>
                <div className="grid grid-cols-2 gap-2 text-xs">
                  {Object.entries(channelsStatus.channels).map(([name, info]) => (
                    <div key={name} className="rounded-lg border p-2.5">
                      <div className="flex items-center justify-between">
                        <span className="font-mono-tabular font-medium">{name}</span>
                        <Badge variant="outline" className="text-[10px]">
                          {String(info.mode || info.backend || "ready")}
                        </Badge>
                      </div>
                    </div>
                  ))}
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
          </>
        )}
      </section>

      {/* Right Pane: Restricted Audit Trail */}
      <section className="flex flex-col gap-4 p-5 lg:col-span-7 lg:p-8">
        <div className="flex items-center justify-between border-b pb-4">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-foreground" />
            <h2 className="text-sm font-semibold text-foreground">
              Restricted Audit Trail ({isLoading && events.length === 0 ? "…" : events.length})
            </h2>
          </div>
          <span className="text-xs text-muted-foreground">
            Redacted diffs only · No credentials or raw messages
          </span>
        </div>

        <div className="overflow-x-auto rounded-xl border">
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
              {isLoading && events.length === 0 ? (
                <GovernanceAuditSkeleton />
              ) : (
                events.map((ev) => (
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
                ))
              )}
              {!isLoading && events.length === 0 ? (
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

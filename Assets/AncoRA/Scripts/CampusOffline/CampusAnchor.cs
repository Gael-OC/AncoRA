using System;
using System.Collections.Generic;
using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>One accepted localization: which campus points the camera saw, and along which rays.</summary>
    public sealed class CampusObservation
    {
        public const int ValuesPerPoint = 5;
        public const int MinPoints = 12;

        public Pose Optical { get; private set; }
        /// <summary>Single view estimate of the campus root, already levelled. Used as a hypothesis.</summary>
        public Pose Root { get; private set; }
        public Vector3[] Points { get; private set; }
        /// <summary>Normalized image coordinates, x right and y down.</summary>
        public Vector2[] Rays { get; private set; }
        public float Focal { get; private set; }
        public bool Strong { get; private set; }

        public CampusObservation(Pose optical, Pose root, Vector3[] points, Vector2[] rays, float focal, bool strong)
        {
            Optical = optical;
            Root = root;
            Points = points;
            Rays = rays;
            Focal = focal;
            Strong = strong;
        }

        /// <param name="support">Ray x, ray y and map X, Y, Z for every inlier sent by the engine.</param>
        public static bool TryCreate(float[] support, float focal, Matrix4x4 mapToCampus, Pose optical, Pose root,
            bool strong, out CampusObservation observation)
        {
            observation = null;
            if (support == null || support.Length % ValuesPerPoint != 0 ||
                support.Length / ValuesPerPoint < MinPoints || !(focal > 0f) || float.IsInfinity(focal))
                return false;
            foreach (float value in support)
                if (float.IsNaN(value) || float.IsInfinity(value))
                    return false;
            var points = new Vector3[support.Length / ValuesPerPoint];
            var rays = new Vector2[points.Length];
            for (int i = 0; i < points.Length; i++)
            {
                int at = i * ValuesPerPoint;
                rays[i] = new Vector2(support[at], support[at + 1]);
                points[i] = mapToCampus.MultiplyPoint3x4(new Vector3(support[at + 2], support[at + 3], support[at + 4]));
            }
            observation = new CampusObservation(optical, root, points, rays, focal, strong);
            return true;
        }
    }

    /// <summary>
    /// Places the whole campus from every recent localization at once. ARCore gives how the camera moved between
    /// them, so they all constrain the same four unknowns: one turn around gravity and one translation. A first
    /// reading that was wrong is outvoted by the following ones instead of staying until a manual reset. When the
    /// last three readings agree with each other and not with what is drawn, the older ones are dropped: ARCore
    /// moved its own frame (metres were seen in a recorded walk) and they no longer describe it.
    /// </summary>
    public sealed class CampusAnchor
    {
        public const int MaxObservations = 16;
        public const int MaxPerView = 3;
        public const float ViewMeters = .75f;
        public const float ViewDegrees = 12f;
        public const float JumpMeters = 1f;
        public const float JumpDegrees = 6f;
        public const int RestartAfter = 3;
        const float HuberPixels = 3f;
        const float ConsistentPixels = 6f;
        const float OutlierPixels = 30f;
        const float ForgetMeters = 40f;
        const float MinDepth = .1f;

        sealed class Entry
        {
            public CampusObservation seen;
            public float walked, weight, agreement;
            /// <summary>Gravity aligned pose that best fits this picture alone.</summary>
            public Pose fit;
        }

        readonly List<Entry> window = new(), disagreeing = new();
        Vector3 up = Vector3.up, lastCamera;
        float walked;

        public bool HasPose { get; private set; }
        public bool AwaitingConfirmation { get; private set; }
        public Pose Target { get; private set; }
        public int Count => window.Count;

        public void Reset()
        {
            window.Clear();
            disagreeing.Clear();
            walked = 0f;
            HasPose = false;
            AwaitingConfirmation = false;
        }

        /// <summary>Stops asking for a fast repeat; the evidence already gathered stays.</summary>
        public void ClearPending() => AwaitingConfirmation = false;

        /// <summary>Replayed poses carry no image support and are shown exactly as computed.</summary>
        public void Place(Pose root)
        {
            Reset();
            Target = root;
            HasPose = true;
        }

        public bool TryAdd(CampusObservation seen, Vector3 worldUp, out string reason)
        {
            reason = "";
            up = worldUp.normalized;
            if (window.Count > 0)
                walked += Vector3.Distance(lastCamera, seen.Optical.position);
            lastCamera = seen.Optical.position;
            Remember(seen);

            var newest = window[window.Count - 1];
            // Levelling a single view can leave it a few pixels off its own points; fit it to them first.
            var alone = new List<Entry> { newest };
            newest.fit = Refine(seen.Root, alone);
            if (HasPose)
            {
                Support(Target, alone);
                if (newest.agreement < .5f) disagreeing.Add(newest);
                else disagreeing.Clear();
                if (disagreeing.Count >= RestartAfter && TryRestart()) return true;
            }

            Pose best = Solve(window, HasPose ? Target : newest.fit);

            int agreeing = 0;
            foreach (var entry in window)
                if (entry.agreement >= .5f) agreeing++;
            bool jumps = HasPose && (Displacement(Target, best, seen.Optical.position) > JumpMeters ||
                Quaternion.Angle(Target.rotation, best.rotation) > JumpDegrees);
            bool placesAlone = seen.Strong && newest.agreement >= .5f;
            string pending = !HasPose && !placesAlone && agreeing < 2 ? "La primera pose necesita otra observación concordante."
                : HasPose && newest.agreement < .5f ? "La corrección necesita otra pose concordante."
                : jumps && agreeing < 2 ? "La corrección necesita otra pose concordante."
                : null;
            if (pending != null)
            {
                reason = pending;
                AwaitingConfirmation = true;
                return false;
            }
            Accept(best);
            return true;
        }

        void Accept(Pose root)
        {
            Target = root;
            HasPose = true;
            AwaitingConfirmation = false;
            disagreeing.Clear();
        }

        /// <summary>Replaces the old evidence when the latest readings all point somewhere else.</summary>
        bool TryRestart()
        {
            Pose root = Solve(disagreeing, disagreeing[0].fit);
            if (disagreeing.Exists(e => e.agreement < .5f))
            {
                disagreeing.RemoveAt(0);
                return false;
            }
            window.Clear();
            window.AddRange(disagreeing);
            Accept(root);
            return true;
        }

        /// <summary>The pose with most support among the given start and each picture's own fit, then refined.</summary>
        Pose Solve(List<Entry> entries, Pose best)
        {
            float bestSupport = Support(best, entries);
            foreach (var entry in entries)
            {
                float support = Support(entry.fit, entries);
                if (support > bestSupport)
                {
                    bestSupport = support;
                    best = entry.fit;
                }
            }
            for (int pass = 0; pass < 3; pass++)
            {
                Support(best, entries);
                var consistent = entries.FindAll(e => e.agreement >= .5f);
                if (consistent.Count == 0) break;
                best = Refine(best, consistent);
            }
            Support(best, entries);
            return best;
        }

        /// <summary>How far a point fixed to the campus moves when the root changes.</summary>
        public static float Displacement(Pose from, Pose to, Vector3 point)
        {
            Vector3 local = Quaternion.Inverse(from.rotation) * (point - from.position);
            return Vector3.Distance(to.position + to.rotation * local, point);
        }

        void Remember(CampusObservation seen)
        {
            // Standing still must not push the other viewpoints out of the window.
            int oldest = -1, near = 0;
            for (int i = 0; i < window.Count; i++)
            {
                var other = window[i].seen.Optical;
                if (Vector3.Distance(other.position, seen.Optical.position) >= ViewMeters ||
                    Quaternion.Angle(other.rotation, seen.Optical.rotation) >= ViewDegrees)
                    continue;
                if (oldest < 0) oldest = i;
                near++;
            }
            if (near >= MaxPerView) window.RemoveAt(oldest);
            window.Add(new Entry { seen = seen, walked = walked });
            if (window.Count > MaxObservations) window.RemoveAt(0);
            // ARCore drifts with distance: what was measured far back counts less.
            foreach (var entry in window)
                entry.weight = Mathf.Exp(-(walked - entry.walked) / ForgetMeters);
        }

        static float Error(CampusObservation seen, Quaternion toCamera, Pose root, int i)
        {
            Vector3 camera = toCamera * (root.position + root.rotation * seen.Points[i] - seen.Optical.position);
            if (camera.z <= MinDepth) return 1000f;
            float u = camera.x / camera.z - seen.Rays[i].x, v = -camera.y / camera.z - seen.Rays[i].y;
            return Mathf.Sqrt(u * u + v * v) * seen.Focal;
        }

        float Support(Pose root, List<Entry> entries)
        {
            float total = 0f;
            foreach (var entry in entries)
            {
                var seen = entry.seen;
                var toCamera = Quaternion.Inverse(seen.Optical.rotation);
                float sum = 0f;
                int good = 0;
                for (int i = 0; i < seen.Points.Length; i++)
                {
                    float error = Error(seen, toCamera, root, i);
                    if (error >= ConsistentPixels) continue;
                    good++;
                    sum += 1f - error * error / (ConsistentPixels * ConsistentPixels);
                }
                entry.agreement = (float)good / seen.Points.Length;
                total += entry.weight * sum;
            }
            return total;
        }

        double Cost(Pose root, List<Entry> used)
        {
            double total = 0;
            foreach (var entry in used)
            {
                var seen = entry.seen;
                var toCamera = Quaternion.Inverse(seen.Optical.rotation);
                for (int i = 0; i < seen.Points.Length; i++)
                {
                    float error = Error(seen, toCamera, root, i);
                    total += entry.weight * (error < HuberPixels ? .5f * error * error
                        : HuberPixels * (Mathf.Min(error, OutlierPixels) - .5f * HuberPixels));
                }
            }
            return total;
        }

        /// <summary>Robust Levenberg-Marquardt over the turn around gravity and the translation.</summary>
        Pose Refine(Pose root, List<Entry> used)
        {
            var normal = new double[4, 4];
            var gradient = new double[4];
            var jacobian = new double[2, 4];
            var residual = new double[2];
            double damping = 1e-3, current = Cost(root, used);
            for (int iteration = 0; iteration < 15; iteration++)
            {
                Array.Clear(normal, 0, normal.Length);
                Array.Clear(gradient, 0, gradient.Length);
                // Turning around the observed points, not the campus origin, keeps the system well conditioned.
                Vector3 pivot = Pivot(root, used);
                foreach (var entry in used)
                {
                    var seen = entry.seen;
                    var toCamera = Quaternion.Inverse(seen.Optical.rotation);
                    Vector3 x = toCamera * Vector3.right, y = toCamera * Vector3.up, z = toCamera * Vector3.forward;
                    for (int i = 0; i < seen.Points.Length; i++)
                    {
                        Vector3 world = root.position + root.rotation * seen.Points[i];
                        Vector3 camera = toCamera * (world - seen.Optical.position);
                        if (camera.z <= MinDepth) continue;
                        double inverse = 1.0 / camera.z;
                        residual[0] = (camera.x * inverse - seen.Rays[i].x) * seen.Focal;
                        residual[1] = (-camera.y * inverse - seen.Rays[i].y) * seen.Focal;
                        double error = Math.Sqrt(residual[0] * residual[0] + residual[1] * residual[1]);
                        if (error > OutlierPixels) continue;
                        double weight = entry.weight * (error < HuberPixels ? 1.0 : HuberPixels / error);
                        Vector3 turn = toCamera * Vector3.Cross(up, world - pivot);
                        for (int p = 0; p < 4; p++)
                        {
                            Vector3 d = p == 0 ? turn : p == 1 ? x : p == 2 ? y : z;
                            jacobian[0, p] = seen.Focal * (d.x * inverse - camera.x * d.z * inverse * inverse);
                            jacobian[1, p] = -seen.Focal * (d.y * inverse - camera.y * d.z * inverse * inverse);
                        }
                        for (int a = 0; a < 4; a++)
                        {
                            gradient[a] += weight * (jacobian[0, a] * residual[0] + jacobian[1, a] * residual[1]);
                            for (int b = 0; b < 4; b++)
                                normal[a, b] += weight * (jacobian[0, a] * jacobian[0, b] + jacobian[1, a] * jacobian[1, b]);
                        }
                    }
                }
                if (!Solve(normal, gradient, damping, out var step)) break;
                var turnBy = Quaternion.AngleAxis((float)(step[0] * Mathf.Rad2Deg), up);
                var trial = new Pose(
                    pivot + turnBy * (root.position - pivot) + new Vector3((float)step[1], (float)step[2], (float)step[3]),
                    turnBy * root.rotation);
                double cost = Cost(trial, used);
                if (cost < current)
                {
                    root = trial;
                    current = cost;
                    damping *= .3;
                    if (Math.Abs(step[0]) < 1e-5 && Math.Abs(step[1]) < 1e-4 && Math.Abs(step[2]) < 1e-4 &&
                        Math.Abs(step[3]) < 1e-4) break;
                }
                else damping *= 10;
            }
            return root;
        }

        static Vector3 Pivot(Pose root, List<Entry> used)
        {
            Vector3 sum = Vector3.zero;
            int count = 0;
            foreach (var entry in used)
            {
                foreach (var point in entry.seen.Points)
                {
                    sum += point;
                    count++;
                }
            }
            return count == 0 ? root.position : root.position + root.rotation * (sum / count);
        }

        /// <summary>Solves (normal + damping·diagonal) step = -gradient by elimination with pivoting.</summary>
        static bool Solve(double[,] normal, double[] gradient, double damping, out double[] step)
        {
            var m = new double[4, 5];
            step = new double[4];
            for (int r = 0; r < 4; r++)
            {
                for (int c = 0; c < 4; c++) m[r, c] = normal[r, c];
                m[r, r] += damping * Math.Max(normal[r, r], 1e-6);
                m[r, 4] = -gradient[r];
            }
            for (int c = 0; c < 4; c++)
            {
                int pivot = c;
                for (int r = c + 1; r < 4; r++)
                    if (Math.Abs(m[r, c]) > Math.Abs(m[pivot, c])) pivot = r;
                if (Math.Abs(m[pivot, c]) < 1e-12) return false;
                for (int k = 0; k < 5; k++) (m[c, k], m[pivot, k]) = (m[pivot, k], m[c, k]);
                for (int r = 0; r < 4; r++)
                {
                    if (r == c) continue;
                    double factor = m[r, c] / m[c, c];
                    for (int k = c; k < 5; k++) m[r, k] -= factor * m[c, k];
                }
            }
            for (int r = 0; r < 4; r++) step[r] = m[r, 4] / m[r, r];
            return true;
        }
    }
}

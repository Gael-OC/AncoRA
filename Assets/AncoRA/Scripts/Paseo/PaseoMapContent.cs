using System.Collections.Generic;
using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// The content of one building: its box, child of the shared campus anchor (AnclaCampus).
    /// The name and description are drawn by CampusOfflineUi. Keeps its class name so scene references stay valid.
    /// </summary>
    [DisallowMultipleComponent]
    public sealed class PaseoMapContent : MonoBehaviour
    {
        // The building's maps in edificio.json order, and the one whose frame is the building frame (0 in campus mode).
        [SerializeField] int[] mapIds = System.Array.Empty<int>();
        [SerializeField] int referenceMapId;
        [SerializeField] string buildingId;
        [SerializeField] string buildingName;
        [SerializeField] string description;
        // Optional info for the building sheet (edificio.json «construido» and «foto»); written by Prepare.
        [SerializeField] string builtYear;
        [SerializeField] Texture2D photo;
        [SerializeField] EdificioFacadeFrame box;
        // Centre of the building box on the ground (edificio.json «gps»), for the search by distance (PaseoSearchPlan).
        [SerializeField] bool hasGps;
        [SerializeField] double latitude;
        [SerializeField] double longitude;
        // Normalized mesh baked in the Editor; scales with the measured box and shares its pose.
        [SerializeField] Transform buildingModel;
        [SerializeField] string modelStyle;
        [SerializeField] float modelMargin = 0.4f;
        // Sides left out of the models (PaseoHiddenSides bits); written by Prepare from edificio.json.
        [SerializeField] int hiddenSides;
        // Era models (index = PaseoEpoch). 2000 is the demo model above and «Actualidad» has none; an era without its own
        // model falls back to the demo model.
        [SerializeField] Transform[] epochModels = new Transform[PaseoEpochs.Count];

        // edificio.json «oculta»: the maps still locate, but the box and the card of this building are not drawn.
        [SerializeField] bool boxHidden;
        // edificio.json «buscar»: false keeps this building's maps out of the localization search.
        [SerializeField] bool searchable = true;

        // The building is on screen (the tour located it).
        bool shown;
        bool showDiagnosticBox;

        // The era on show and, while it changes, the one leaving (PaseoEpochs.Evaluate drives both cuts).
        PaseoEpoch epoch = PaseoEpoch.Y2000;
        PaseoEpoch leaving;
        bool changing;
        bool changeHasOutgoing;
        float changeStart;
        MaterialPropertyBlock revealBlock;
        static readonly int RevealId = Shader.PropertyToID("_Reveal");
        static readonly int CullId = Shader.PropertyToID("_Cull");
        // Renderers drawing copies of their materials for now, with the materials to give back.
        readonly Dictionary<Renderer, Material[]> opened = new();
        // Materials made by this building, which can be changed in place.
        readonly HashSet<Material> ownMaterials = new();
        static readonly int RevealRangeId = Shader.PropertyToID("_RevealRange");

        public IReadOnlyList<int> MapIds => mapIds;
        public int ReferenceMapId => referenceMapId;
        public string BuildingId => buildingId;
        public string BuildingName => buildingName;
        public string Description => description;
        public string BuiltYear => builtYear;
        public Texture2D Photo => photo;
        /// <summary>The building has a description to show in its info sheet; without one the card offers no button.</summary>
        public bool HasInfo => !string.IsNullOrWhiteSpace(description);
        public bool HasGps => hasGps;
        public double Latitude => latitude;
        public double Longitude => longitude;
        /// <summary>The building is located and on screen (its box is drawn unless <see cref="BoxHidden"/>).</summary>
        public bool IsShown => shown;
        /// <summary>The box is drawn: located and not switched off in edificio.json.</summary>
        public bool IsDrawn => shown && !boxHidden;
        /// <summary>A model of this building is being drawn, also the one leaving during a change.</summary>
        public bool HasModelOnScreen => IsDrawn &&
            (ModelFor(epoch) != null || changing && ModelFor(leaving) != null);
        public bool BoxHidden => boxHidden;
        public bool Searchable => searchable;
        public EdificioFacadeFrame Box => box;
        public Transform BuildingModel => buildingModel;
        public string ModelStyle => modelStyle;
        public PaseoEpoch Epoch => epoch;
        public bool EpochChanging => changing;
        /// <summary>The building has at least one model (otherwise the diagnostic box is drawn, whatever the era).</summary>
        public bool HasModels => buildingModel != null || System.Array.Exists(epochModels ?? System.Array.Empty<Transform>(), m => m != null);

        /// <summary>The model drawn for an era: its own, else the demo model; none for «Actualidad».</summary>
        public Transform ModelFor(PaseoEpoch value)
        {
            if (value == PaseoEpoch.Actualidad)
                return null;
            var own = epochModels != null && (int)value < epochModels.Length ? epochModels[(int)value] : null;
#if !ANCORA_CAPTURE
            // A lazily loaded X1 must never show the 2000 pavilion while waiting for its 1950 slot.
            if (value == PaseoEpoch.Y1950 && buildingId == "X1") return own;
#endif
            return own != null ? own : buildingModel;
        }

        /// <summary>The model registered for that era only (no fallback), for validation.</summary>
        public Transform OwnEpochModel(PaseoEpoch value) =>
            epochModels != null && (int)value < epochModels.Length ? epochModels[(int)value] : null;
        public bool DiagnosticBoxShown => showDiagnosticBox;

        bool boxForTeamOnly;

        /// <summary>
        /// The box is a tool of the team: off, it is never drawn, not even standing in for a model that has not loaded.
        /// The building still counts as drawn (its name and its choice do not depend on the box).
        /// </summary>
        public void SetTeamBox(bool allowed)
        {
            boxForTeamOnly = !allowed;
            SetVisible(shown);
        }

        public void SetDiagnosticBox(bool value)
        {
            showDiagnosticBox = value;
            box.SetOutlineOnly(HasModels && value);
            SetVisible(shown);
        }
        public bool Placed => box != null && box.PlacedByTeam;
        public Vector3 LocalPosition => transform.localPosition;
        public float LocalYaw => transform.localEulerAngles.y;
        public Vector3 SizeMeters => new(box.WidthMeters, box.HeightMeters, box.DepthMeters);

        /// <summary>Model coverage beyond each side and the top of the measured box, in metres.</summary>
        public float ModelMargin => modelMargin;
        public static Vector3 ModelScale(Vector3 size, float margin = 0.4f) =>
            new(size.x + 2f * margin, size.y + margin, size.z + 2f * margin);
        public static Vector3 ModelPosition(float margin) => new(0f, margin * 0.5f, 0f);

        void FitModel(Transform model, Vector3 size)
        {
            model.localScale = ModelScale(size, modelMargin);
            model.localPosition = ModelPosition(modelMargin);
        }

        public void SetModelMargin(float margin) => modelMargin = margin;
        public int HiddenSides => hiddenSides;
        public void SetHiddenSides(int mask) => hiddenSides = mask;

        /// <summary>Editor setup (PaseoSetup.Prepare).</summary>
        public void Configure(int[] maps, int referenceMap, string building, string displayName, string buildingDescription,
            EdificioFacadeFrame frame)
        {
            mapIds = (int[])maps.Clone();
            referenceMapId = referenceMap;
            buildingId = building;
            buildingName = displayName;
            description = buildingDescription ?? "";
            box = frame;
        }

        /// <summary>Editor setup (PaseoSetup.Prepare): the optional info of the building sheet.</summary>
        public void SetInfo(string built, Texture2D buildingPhoto)
        {
            builtYear = built ?? "";
            photo = buildingPhoto;
        }

        /// <summary>Editor setup (PaseoSetup.Prepare): the building centre, or none.</summary>
        public void SetGps(bool known, double centreLatitude, double centreLongitude)
        {
            hasGps = known;
            latitude = known ? centreLatitude : 0.0;
            longitude = known ? centreLongitude : 0.0;
        }

        /// <summary>Editor setup (PaseoSetup.Prepare).</summary>
        public void SetBoxHidden(bool hidden) => boxHidden = hidden;

        /// <summary>Editor setup (PaseoSetup.Prepare).</summary>
        public void SetSearchable(bool value) => searchable = value;

        /// <summary>Editor setup: replaces the diagnostic frame with an opaque model.</summary>
        public void SetBuildingModel(Transform model, string style)
        {
            buildingModel = model;
            modelStyle = style;
            if (buildingModel != null)
                FitModel(buildingModel, SizeMeters);
            SetVisible(shown);
        }

        /// <summary>Editor setup (PaseoSetup.Prepare): the model of 1950 or 1980.</summary>
        public void SetEpochModel(PaseoEpoch value, Transform model)
        {
            if (value != PaseoEpoch.Y1950 && value != PaseoEpoch.Y1980)
                throw new System.ArgumentException($"La época {value} no lleva modelo propio.");
            if (epochModels == null || epochModels.Length != PaseoEpochs.Count)
                System.Array.Resize(ref epochModels, PaseoEpochs.Count);
            epochModels[(int)value] = model;
            if (model != null)
                FitModel(model, SizeMeters);
            SetVisible(shown);
        }

        /// <summary>
        /// Shows another era. Animated only while the building is drawn: the leaving model comes down from the top, then
        /// the new one rises from the ground. Asking again mid-change starts over from the era already chosen.
        /// </summary>
        public void SetEpoch(PaseoEpoch value, bool animate)
        {
            if (value == epoch)
                return;
            var from = ModelFor(epoch);
            var to = ModelFor(value);
            leaving = epoch;
            epoch = value;
            changing = animate && shown && !boxHidden && from != to;
            changeHasOutgoing = from != null;
            changeStart = Time.unscaledTime;
            ApplyModels();
            if (changing)
                Step();
        }

        void Update()
        {
            if (changing)
                Step();
        }

        void Step()
        {
            var step = PaseoEpochs.Evaluate(Time.unscaledTime - changeStart, changeHasOutgoing);
            if (step.Done)
            {
                changing = false;
                ApplyModels();
                return;
            }
            var to = ModelFor(epoch);
            var from = ModelFor(leaving);
            if (from != null && from != to)
                SetReveal(from, step.OutReveal);
            if (to != null)
                SetReveal(to, step.InReveal);
        }

        void SetReveal(Transform model, float reveal)
        {
            if (!model.TryGetComponent<Renderer>(out var renderer))
                return;
            ShowInside(renderer, reveal < 1f);
            if (reveal >= 1f)
            {
                // Back in the SRP batch once the model is whole.
                renderer.SetPropertyBlock(null);
                return;
            }
            revealBlock ??= new MaterialPropertyBlock();
            renderer.GetPropertyBlock(revealBlock);
            var bounds = model.TryGetComponent<MeshFilter>(out var filter) && filter.sharedMesh != null
                ? filter.sharedMesh.bounds : new Bounds(Vector3.zero, Vector3.one);
            revealBlock.SetVector(RevealRangeId, new Vector4(bounds.min.y - 0.05f, bounds.max.y + 0.05f, 0f, 0f));
            revealBlock.SetFloat(RevealId, reveal);
            renderer.SetPropertyBlock(revealBlock);
        }

        public static bool HasAuthoredPbr(MeshRenderer renderer)
        {
            var mats = renderer.sharedMaterials;
            if (mats == null) return false;
            for (int i = 0; i < mats.Length; i++)
                if (mats[i] != null && mats[i].shader != null && mats[i].shader.name == "AncoRA/Paseo/EdificioPBR")
                    return true;
            return false;
        }

#if !ANCORA_CAPTURE
        [SerializeField] Shader facadeShader;
        [SerializeField] Texture2D[] facadeTextures;

#if UNITY_EDITOR
        public void SetFacadeAssets(Shader shader, Texture2D[] textures)
        {
            facadeShader = shader;
            facadeTextures = textures;
        }
#endif

        bool DetailedFacade => facadeShader && facadeShader.isSupported && facadeTextures != null &&
            facadeTextures.Length == PaseoPeriodBuilding.TextureCount;

        Material FacadeMaterial(Vector3 size, PaseoEpoch era)
        {
            if (!DetailedFacade)
                return PaseoPeriodRenderer.Finish(size, era switch
                {
                    PaseoEpoch.Y1950 => PaseoPeriodRenderer.Surface.Plaster,
                    PaseoEpoch.Y1980 => PaseoPeriodRenderer.Surface.Gallery,
                    _ => PaseoPeriodRenderer.Surface.Campus
                });
            var material = new Material(facadeShader);
            material.SetVector("_Meters", new Vector4(size.x, size.y, size.z, (int)era));
            for (int i = 0; i < facadeTextures.Length; i++)
                material.SetTexture("_Map" + i, facadeTextures[i]);
            return material;
        }

        // Resolve each era independently: during a transition both meshes can be visible.
        readonly (Mesh mesh, Material finish, Material contact)[] facades = new (Mesh, Material, Material)[PaseoEpochs.Count];

        void PrepareFacade(Transform model)
        {
            if (!Application.isPlaying) return;
            var era = model == buildingModel ? PaseoEpoch.Y2000
                : model == OwnEpochModel(PaseoEpoch.Y1980) ? PaseoEpoch.Y1980
                : model == OwnEpochModel(PaseoEpoch.Y1950) ? PaseoEpoch.Y1950 : PaseoEpoch.Actualidad;
            if (era == PaseoEpoch.Actualidad || !model.TryGetComponent<MeshFilter>(out var filter)
                || !model.TryGetComponent<MeshRenderer>(out var renderer)) return;

            ref var facade = ref facades[(int)era];
            if (facade.mesh == null)
            {
                Vector3 size = model.localScale;
                var source = PaseoPeriodBuilding.Create(buildingId, size.x, size.y, size.z, era);
                if (source == null) return;
                if (DetailedFacade)
                {
                    var slope = box.Sections.Count == 1 ? box.Sections[0].baseOffsetFraction * SizeMeters.y : Vector2.zero;
                    source.AddGroundContact(size.x, size.z, Mathf.Min(0, slope.x), Mathf.Min(0, slope.y));
                }
                source.RemoveHidden(hiddenSides, size);
                facade.mesh = PaseoPeriodRenderer.Upload(source, $"Fachada {PaseoEpochs.Key(era)} {buildingId}", size, DetailedFacade);
                facade.finish = FacadeMaterial(size, era);
                ownMaterials.Add(facade.finish);
                if (DetailedFacade)
                {
                    facade.contact = new Material(facade.finish) { renderQueue = facade.finish.renderQueue + 1 };
                    facade.contact.SetFloat("_WriteDepth", 0);
                    ownMaterials.Add(facade.contact);
                    var shadow = model.gameObject.AddComponent<PaseoFacadeShadow>();
                    shadow.Configure(facade.mesh, facade.finish, facade.contact, size);
                }
            }
            if (filter.sharedMesh == facade.mesh) return;
            filter.sharedMesh = facade.mesh;
            renderer.sharedMaterials = facade.contact ? new[] { facade.finish, facade.contact } : new[] { facade.finish };
        }

        void DestroyFacades()
        {
            foreach (var facade in facades)
            {
                if (facade.mesh != null) Destroy(facade.mesh);
                if (facade.finish != null) Destroy(facade.finish);
                if (facade.contact != null) Destroy(facade.contact);
            }
        }
#endif

        void OnDestroy()
        {
            // The copies still in use when the building goes away.
            foreach (var renderer in opened.Keys)
                if (renderer != null)
                    foreach (var material in renderer.sharedMaterials)
                        if (material != null) Destroy(material);
            opened.Clear();
#if !ANCORA_CAPTURE
            DestroyFacades();
#endif
        }

        // Only front faces are drawn. While a model rises from the ground its inside shows: the facade materials of this
        // building switch to both sides, and shared ones are swapped for copies that do.
        void ShowInside(Renderer renderer, bool show)
        {
            var current = renderer.sharedMaterials;
            if (current.Length > 0 && ownMaterials.Contains(current[0]))
            {
                foreach (var material in current)
                    material.SetFloat(CullId, show ? 0f : 2f);
            }
            else if (opened.TryGetValue(renderer, out var closed))
            {
                if (show) return;
                foreach (var material in renderer.sharedMaterials)
                    if (material != null) Destroy(material);
                renderer.sharedMaterials = closed;
                opened.Remove(renderer);
            }
            else if (show && Application.isPlaying)
            {
                closed = renderer.sharedMaterials;
                var open = new Material[closed.Length];
                for (int i = 0; i < open.Length; i++)
                {
                    if (closed[i] == null) continue;
                    open[i] = new Material(closed[i]) { renderQueue = closed[i].renderQueue };
                    open[i].SetFloat(CullId, 0f);
                }
                renderer.sharedMaterials = open;
                opened.Add(renderer, closed);
            }
        }

        void ApplyModels()
        {
            var current = ModelFor(epoch);
            var outgoing = changing ? ModelFor(leaving) : null;
            foreach (var model in AllModels())
            {
                bool on = shown && !boxHidden && (model == current || model == outgoing);
#if !ANCORA_CAPTURE
                if (on) PrepareFacade(model);
#endif
                model.gameObject.SetActive(on);
                if (!changing)
                    SetReveal(model, 1f);
            }
        }

        IEnumerable<Transform> AllModels()
        {
            if (buildingModel != null)
                yield return buildingModel;
            if (epochModels == null)
                yield break;
            foreach (var model in epochModels)
                if (model != null && model != buildingModel)
                    yield return model;
        }

        public void SetPose(Vector3 localPosition, float yaw, bool placed)
        {
            transform.localPosition = localPosition;
            transform.localRotation = Quaternion.Euler(0f, yaw, 0f);
            box.MarkPlaced(placed);
        }

        public void SetSize(Vector3 size, bool solid)
        {
            box.SetSize(size.x, size.y, size.z);
            box.SetSolid(solid);
            foreach (var model in AllModels())
                FitModel(model, size);
        }

        public void SetVisible(bool visible)
        {
            shown = visible;
            box.SetVisible(visible && !boxHidden && !boxForTeamOnly && (!HasModels || showDiagnosticBox));
            ApplyModels();
        }
    }
}

using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.RegularExpressions;
using UnityEngine;

namespace AncorRA.AR
{
    /// <summary>
    /// edificio.json of one building of the tour. Field names are Spanish because the team edits these files by hand,
    /// and they match the JSON keys one to one (JsonUtility).
    /// </summary>
    [Serializable]
    public sealed class PaseoBuildingConfig
    {
        public string nombre;
        public string descripcion = "";
        // Optional, for the building info sheet: year built (free text, e.g. "1958") and a photo file in the same folder.
        public string construido = "";
        public string foto = "";
        public float[] tamano = { 20f, 8f, 12f };
        public bool solido;
        // Optional building architecture preset baked by Prepare. Blank keeps the diagnostic box.
        public string modelo;
        // Coverage beyond each side and above the measured box, in metres.
        public float margenModelo = 0.4f;
        // Sides nobody sees from the walk («+x», «-x», «+z», «-z» of the model): their facade is not drawn.
        public string[] carasOcultas;
        // True: the building stays registered in the campus frame, but its box and card are not drawn.
        public bool oculta;
        // False: excluded from active search/selection heuristics.
        public bool buscar = true;
        public PaseoGpsPoint gps;
        // Pose of the building box in the shared campus frame (metres and degrees, Unity axes: x east, y up, z north).
        public PaseoCampusPose campus;
        // The face the sidewalk looks at (+z, -z, +x, -x, in the box frame).
        public string frente;
    }

    /// <summary>Centre of the building box on the ground (degrees, WGS84).</summary>
    [Serializable]
    public sealed class PaseoGpsPoint
    {
        public double latitud;
        public double longitud;
    }

    /// <summary>
    /// Pose of the building box in the campus frame, from the campus cloud (metres and degrees, Unity axes: x east, y up,
    /// z north). «nube» records the cloud source this pose was measured in.
    /// </summary>
    [Serializable]
    public sealed class PaseoCampusPose
    {
        public float[] posicion;
        public float giro;
        public string nube;
    }

    public sealed class PaseoValidation
    {
        public readonly List<string> Errors = new();
        public readonly List<string> Warnings = new();
        public bool Ok => Errors.Count == 0;
    }

    public static class PaseoConfig
    {
        public const string FileName = "edificio.json";

        // A filler value, not a measurement: the team sizes each box on site.
        public static readonly float[] DefaultSize = { 20f, 8f, 12f };
        public static readonly string[] BuildingModels = { "academico", "pabellon", "clasico" };

        public static PaseoBuildingConfig Parse(string json)
        {
            if (string.IsNullOrWhiteSpace(json))
                throw new FormatException("edificio.json está vacío.");
            PaseoBuildingConfig config;
            try
            {
                config = JsonUtility.FromJson<PaseoBuildingConfig>(json);
            }
            catch (ArgumentException e)
            {
                throw new FormatException($"edificio.json no es JSON válido: {e.Message}");
            }
            if (config == null)
                throw new FormatException("edificio.json no es un objeto JSON.");

            // JsonUtility leaves absent arrays and objects null or empty; normalise so callers never check.
            if (config.tamano == null || config.tamano.Length == 0)
                config.tamano = (float[])DefaultSize.Clone();
            config.descripcion ??= "";
            config.construido ??= "";
            config.foto ??= "";
            return config;
        }

        public static string Serialize(PaseoBuildingConfig config)
        {
            string json = JsonUtility.ToJson(config, true);
            if (!HasCampus(config))
                json = EmptyCampus.Replace(json, "");
            if (string.IsNullOrWhiteSpace(config.construido))
                json = EmptyBuilt.Replace(json, "");
            if (string.IsNullOrWhiteSpace(config.foto))
                json = EmptyPhoto.Replace(json, "");
            if (string.IsNullOrWhiteSpace(config.frente))
                json = EmptyFront.Replace(json, "");
            json = TrailingComma.Replace(json, "$1");
            return json;
        }

        static readonly Regex EmptyBuilt = new(@"[ \t]*""construido"":\s*"""",?\r?\n");
        static readonly Regex EmptyFront = new(@"[ \t]*""frente"":\s*"""",?\r?\n");
        static readonly Regex EmptyPhoto = new(@"[ \t]*""foto"":\s*"""",?\r?\n");
        static readonly Regex EmptyCampus = new(@"[ \t]*""campus"":\s*\{[^{}]*\},?\r?\n");
        static readonly Regex TrailingComma = new(@",(\s*[}\]])");

        /// <summary>JsonUtility leaves an absent «gps» at 0, 0 (in the Atlantic): that means no centre.</summary>
        public static bool HasGps(PaseoBuildingConfig config) => config.gps != null && (config.gps.latitud != 0.0 || config.gps.longitud != 0.0);

        /// <summary>
        /// JsonUtility builds an empty «campus» when the key is absent, so presence means a position with three numbers.
        /// </summary>
        public static bool HasCampus(PaseoBuildingConfig config) =>
            config.campus != null && config.campus.posicion != null && config.campus.posicion.Length == 3;

        public static PaseoValidation Validate(string buildingId, PaseoBuildingConfig config, ICollection<string> filesInFolder)
        {
            var result = new PaseoValidation();
            string where = $"Edificio {buildingId}";
            if (string.IsNullOrWhiteSpace(config.nombre))
                result.Errors.Add($"{where}: falta «nombre».");
            if (config.tamano == null || config.tamano.Length != 3 || config.tamano.Any(v => !IsFinite(v) || v < 0.1f))
                result.Errors.Add($"{where}: «tamano» debe tener tres medidas (ancho, alto, fondo) de al menos 0,1 m.");
            if (!IsFinite(config.margenModelo) || config.margenModelo < 0f)
                result.Errors.Add($"{where}: «margenModelo» debe ser un número no negativo en metros.");
            foreach (var side in config.carasOcultas ?? Array.Empty<string>())
                if (Array.IndexOf(PaseoHiddenSides.Names, side) < 0)
                    result.Errors.Add($"{where}: «carasOcultas» solo admite {string.Join(", ", PaseoHiddenSides.Names)}.");
            if (!string.IsNullOrWhiteSpace(config.modelo) && Array.IndexOf(BuildingModels, config.modelo) < 0)
                result.Errors.Add($"{where}: «modelo» desconocido (válidos: {string.Join(", ", BuildingModels)}).");
            if (string.IsNullOrWhiteSpace(config.descripcion))
                result.Warnings.Add($"{where}: sin «descripcion»; la tarjeta del edificio mostrará solo el nombre.");
            if (!string.IsNullOrWhiteSpace(config.foto) && (filesInFolder == null || !filesInFolder.Contains(config.foto)))
                result.Warnings.Add($"{where}: «foto» ({config.foto}) no está en la carpeta del edificio; la ficha no mostrará foto.");
            if (!HasGps(config))
                result.Warnings.Add($"{where}: sin «gps» (centro de la caja); la búsqueda por cercanía lo deja después de los edificios con GPS.");
            else if (Math.Abs(config.gps.latitud) > 90.0 || Math.Abs(config.gps.longitud) > 180.0)
                result.Errors.Add($"{where}: «gps» fuera de rango (latitud ±90, longitud ±180).");
            bool campus = HasCampus(config);
            var campusPose = config.campus;
            if (campusPose != null && campusPose.posicion != null && campusPose.posicion.Length != 0 && campusPose.posicion.Length != 3)
                result.Errors.Add($"{where}: «campus.posicion» debe tener tres números (este, altura, norte).");
            else if (campus && (campusPose.posicion.Any(v => !IsFinite(v)) || !IsFinite(campusPose.giro)))
                result.Errors.Add($"{where}: «campus.posicion» debe tener tres números y «giro» un número.");
            if (filesInFolder != null)
                foreach (string file in filesInFolder)
                    if (file.EndsWith(".bytes", StringComparison.OrdinalIgnoreCase))
                        result.Errors.Add($"{where}: archivo heredado prohibido {file}.");
            return result;
        }

        public static List<string> ValidateTour(IEnumerable<KeyValuePair<string, PaseoBuildingConfig>> buildings)
        {
            var errors = new List<string>();
            var withCampus = new List<string>();
            var withoutCampus = new List<string>();
            foreach (var pair in buildings)
                (HasCampus(pair.Value) ? withCampus : withoutCampus).Add(pair.Key);
            if (withCampus.Count > 0 && withoutCampus.Count > 0)
                errors.Add($"«campus» está en {string.Join(", ", withCampus)} pero falta en {string.Join(", ", withoutCampus)}: o lo tienen todos los edificios o ninguno.");
            return errors;
        }

        static bool IsFinite(float value) => !float.IsNaN(value) && !float.IsInfinity(value);
    }
}

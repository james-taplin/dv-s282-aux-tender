using System;
using System.Collections.Generic;
using System.Linq;
using CarChanger.Common;
using CarChanger.Common.Configs;
using CarChanger.Game;
using DVLangHelper.Data;
using DV;
using DV.ThingTypes;
using HarmonyLib;
using LocoSim.Implementations;
using LocoSim.Resources;
using SkinManagerMod;
using UnityEngine;
using UnityModManagerNet;

namespace S282AuxTender
{
    /// Only what neither the game nor Car Loader has a part for: passing water to the
    /// vehicle ahead, showing the pipes meanwhile, and offering the S282 options and skins.
    public static class Mod
    {
        public const string Id = "S282_AuxTender", StockTender = "LocoS282B";
        internal static UnityModManager.ModEntry Entry;

        public static bool Load(UnityModManager.ModEntry entry)
        {
            Entry = entry;
            new Harmony(Id).PatchAll();
            return true;
        }
    }

    [HarmonyPatch(typeof(CarSpawner), "Awake")]
    internal static class Spawning
    {
        private static void Postfix(CarSpawner __instance)
        {
            __instance.CarSpawned += car =>
            {
                if (car.carLivery.id == Mod.Id && car.GetComponent<AuxTender>() == null) car.gameObject.AddComponent<AuxTender>();
            };
            Try(TenderOptions.Offer, "No tender options, is Car Changer installed?");
            Try(TenderSkins.Share, "No S282 tender skins, is Skin Manager installed?");
        }

        private static void Try(Action step, string otherwise)
        {
            try { step(); }
            catch (Exception e) { Mod.Entry.Logger.Log(otherwise + " " + e.GetBaseException().Message); }
        }
    }

    public class AuxTender : MonoBehaviour
    {
        private const float Period = .25f, LitresPerSecond = 50f;
        private TrainCar car;
        private GameObject pipes;

        private void Start()
        {
            car = GetComponent<TrainCar>();
            pipes = transform.Find("[aux water pipes]").gameObject;
            InvokeRepeating(nameof(Tick), Period, Period);
        }

        private void Tick() => pipes.SetActive(Feed());

        /// Tops up the vehicle ahead. True while there is water here to give it.
        private bool Feed()
        {
            // Only the back of a tender or the bunker of a tank engine: a chimney end is never fed.
            var ahead = car.frontCoupler.coupledTo;
            if (ahead == null || ahead.isFrontCoupler) return false;
            var from = Water(car);
            var to = Water(ahead.train);
            if (from == null || to == null || from.amountReadOut.Value < 1f) return false;

            float litres = Mathf.Min(LitresPerSecond * Period, from.amountReadOut.Value, to.capacity - to.amountReadOut.Value);
            if (litres > .01f)
            {
                from.consumeExtIn.ExternalValueUpdate(litres);
                to.refillExtIn.ExternalValueUpdate(litres);
            }
            return true;
        }

        private static ResourceContainer Water(TrainCar car) =>
            car.SimController?.resourceContainerController?.GetResourceContainer(ResourceContainerType.WATER);
    }

    /// Car Changer lists its options per vehicle, so the S282 tender's lamps have to be
    /// offered here too. Options that swap the body, hatch, water or coal stay with the
    /// stock tender, Euro Tender above all. One option is our own: no railings.
    /// Kept apart, like the skins below, so the rest runs without the other mod.
    internal static class TenderOptions
    {
        private static ScriptableObject noRailings;  // a Car Changer type here would stop the class loading without it

        public static void Offer()
        {
            if (noRailings == null)
            {
                var option = ScriptableObject.CreateInstance<LocoS282730BConfig>();
                option.ModificationId = "S282AuxNoRailings";
                option.ModificationName = TranslationData.Default("No Railings");
                option.OnConfigApplied += (_, car) => ShowRailings(car, false);
                option.OnConfigUnapplied += (_, car) => ShowRailings(car, true);
                noRailings = option;
            }
            var all = (Dictionary<TrainCarLivery, List<ModelConfig>>)AccessTools.Field(typeof(ChangeManager), "LoadedConfigs").GetValue(null);
            var stock = all.FirstOrDefault(entry => entry.Key.id == Mod.StockTender).Value ?? new List<ModelConfig>();
            var tender = Globals.G.Types.Liveries.First(livery => livery.id == Mod.Id);
            var add = AccessTools.Method(typeof(ChangeManager), "AddToCarLivery");
            foreach (var offered in stock.Where(Fits).Append((ModelConfig)noRailings).ToList()) add.Invoke(null, new object[] { tender, offered });
        }

        private static bool Fits(ModelConfig option) => option.ModificationId != "EuroTender" && (
            option is ModificationGroupConfig group ? group.ModificationsToActivate.All(Fits) :
            option is LocoS282730BConfig tender &&
            !(tender.HideOriginalBody || tender.HideOriginalHatch || tender.HideOriginalWater || tender.ReplaceCoal));

        /// The rails on the body, and what you bump into: the game keeps that part under the interior.
        private static void ShowRailings(GameObject car, bool on)
        {
            foreach (var root in new[] { car.transform, car.GetComponent<TrainCar>().interior })
                if (root != null)
                    foreach (var part in root.GetComponentsInChildren<Transform>(true))
                        if (part.name == "aux_railings") part.gameObject.SetActive(on);
        }
    }

    /// Skin Manager files skins by vehicle. This tender wears the stock one's materials,
    /// so every S282 tender skin fits it, unless a skin was made for this tender itself.
    internal static class TenderSkins
    {
        public static void Share()
        {
            var field = AccessTools.Field(typeof(CustomPaintTheme), "_skins");
            foreach (var theme in SkinProvider.AllThemes)
            {
                var skins = (Dictionary<string, Skin>)field.GetValue(theme);
                if (skins.TryGetValue(Mod.StockTender, out var stock) && (!skins.TryGetValue(Mod.Id, out var own) || own.IsDefault))
                    skins[Mod.Id] = stock;
            }
            Mod.Entry.Logger.Log("Skins shared with the S282 tender: " + SkinProvider.GetSkinsForType(Mod.Id).Count);
        }
    }
}

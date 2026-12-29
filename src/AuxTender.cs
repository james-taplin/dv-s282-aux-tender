using System;
using System.Collections.Generic;
using System.Linq;
using CarChanger.Common;
using CarChanger.Common.Configs;
using CarChanger.Game;
using DV;
using DV.ThingTypes;
using HarmonyLib;
using LocoSim.Implementations;
using LocoSim.Resources;
using UnityEngine;
using UnityModManagerNet;

namespace S282AuxTender
{
    /// Only what neither the game nor Car Loader has a part for: passing water to the
    /// vehicle ahead, showing the pipes meanwhile, and offering the S282 lamps.
    public static class Mod
    {
        public const string Id = "S282_AuxTender";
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
            try { LampOptions.Offer(); }
            catch (Exception e) { Mod.Entry.Logger.Log("No S282 lamp options, is Car Changer installed? " + e.Message); }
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
    /// stock tender, Euro Tender above all. Kept apart so the rest runs without Car Changer.
    internal static class LampOptions
    {
        public static void Offer()
        {
            var all = (Dictionary<TrainCarLivery, List<ModelConfig>>)AccessTools.Field(typeof(ChangeManager), "LoadedConfigs").GetValue(null);
            var stock = all.FirstOrDefault(entry => entry.Key.id == "LocoS282B").Value;
            var lamps = stock?.Where(Fits).ToList();
            if (lamps == null || lamps.Count == 0) return;
            all[Globals.G.Types.Liveries.First(livery => livery.id == Mod.Id)] = lamps;
            Mod.Entry.Logger.Log("Lamp options: " + string.Join(", ", lamps.Select(lamp => lamp.ModificationId)));
        }

        private static bool Fits(ModelConfig option) => option.ModificationId != "EuroTender" && (
            option is ModificationGroupConfig group ? group.ModificationsToActivate.All(Fits) :
            option is LocoS282730BConfig tender &&
            !(tender.HideOriginalBody || tender.HideOriginalHatch || tender.HideOriginalWater || tender.ReplaceCoal));
    }
}

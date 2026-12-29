using System;
using System.Collections;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using DV;
using DV.Simulation.Cars;
using DV.Simulation.Controllers;
using DV.ThingTypes;
using HarmonyLib;
using LocoSim.Resources;
using LocoSim.Implementations;
using UnityEngine;
using UnityModManagerNet;

namespace S282AuxTender
{
    /// What Car Loader cannot do on its own: feed the tender ahead, show the pipes
    /// while doing so, hand the rear lights over, and offer the S282 lamp options.
    public static class Mod
    {
        public const string Id = "S282_AuxTender";
        public static UnityModManager.ModEntry Entry;

        public static bool Load(UnityModManager.ModEntry entry)
        {
            Entry = entry;
            var harmony = new Harmony(Id);
            // One at a time, so a game update that moves one leaves the rest working.
            foreach (var patch in new[] { typeof(Spawning), typeof(RearLights), typeof(AutomaticLights), typeof(BufferSquash) })
            {
                try { harmony.CreateClassProcessor(patch).Patch(); }
                catch (Exception e) { entry.Logger.Error($"{patch.Name} is off: {e}"); }
            }
            return true;
        }

        public static bool IsAux(TrainCar car) => car != null && car.carLivery != null && car.carLivery.id == Id;

        /// The aux tender whose oak beam end is coupled to the back of this car.
        public static TrainCar AuxBehind(TrainCar car)
        {
            if (car == null || car.rearCoupler == null) return null;
            var other = car.rearCoupler.coupledTo;
            return other != null && other.isFrontCoupler && IsAux(other.train) ? other.train : null;
        }
    }

    public class AuxTender : MonoBehaviour
    {
        private const float Period = .25f, LitresPerSecond = 50f, LightsOff = .4f;
        private const string WaterTaken = "water.CONSUME_EXT_IN", Flow = "dynamoFlowDummy.DYNAMO_FLOW_NORMALIZED", RearControl = "headlightsControlRear.EXT_IN";
        private static readonly FieldInfo Provider = AccessTools.Field(typeof(BroadcastPortValueConsumer), "providerPort");
        private static readonly FieldInfo BufferBlock = AccessTools.Field(typeof(Coupler), "fakeBuffersCollider");

        private TrainCar car, darkened;
        private GameObject pipes;
        private Collider[] beam;
        private Collider buffers;

        private void Start()
        {
            car = GetComponent<TrainCar>();
            var found = transform.Find("[aux water pipes]");
            if (found != null) pipes = found.gameObject;
            beam = GetComponentsInChildren<Collider>(true).Where(c => c.name == "Oak beam" && c.GetComponentInParent<TrainCar>() == car).ToArray();
            InvokeRepeating(nameof(Tick), Period, Period);
        }

        /// Once coupled the game lets springs stand in for buffers and drops their
        /// solid block. The beam does the same, or it would rub on curves.
        private void FixedUpdate()
        {
            if (buffers == null && car.frontCoupler != null) buffers = BufferBlock.GetValue(car.frontCoupler) as Collider;
            if (buffers == null) return;
            bool solid = buffers.enabled && !buffers.isTrigger;
            foreach (var part in beam)
                if (part.enabled != solid) part.enabled = solid;
        }

        private void Tick()
        {
            // Only the back of a tender or the bunker of a tank engine: a chimney end is never fed.
            var ahead = car.frontCoupler != null ? car.frontCoupler.coupledTo : null;
            var lead = ahead != null && !ahead.isFrontCoupler ? ahead.train : null;
            if (lead != darkened)
            {
                RearLights.Refresh(darkened);
                RearLights.Refresh(lead);
                darkened = lead;
            }
            // Straight behind an engine that takes a tender, the game wires this one up itself.
            if (!Linked(RearControl)) FollowLights(lead);
            bool feeding = Linked(WaterTaken) ? Water(car)?.amountReadOut.Value >= 1f : Feed(lead);
            if (pipes != null && pipes.activeSelf != feeding) pipes.SetActive(feeding);
        }

        private bool Linked(string port) =>
            car.SimController?.broadcastPortController?.consumers.Any(c => c != null && c.consumerPortId == port && Provider.GetValue(c) != null) ?? false;

        /// Tops up the car ahead. True while there is water here to give it.
        private bool Feed(TrainCar lead)
        {
            var from = Water(car);
            var to = Water(lead);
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
            car == null || car.SimController == null ? null :
            car.SimController.resourceContainerController?.GetResourceContainer(ResourceContainerType.WATER);

        /// Our lamp answers to the rear light switch and dynamo of the car ahead.
        private void FollowLights(TrainCar lead)
        {
            float rear = LightsOff, flow = 0f;
            var sim = lead != null ? lead.SimController : null;
            if (sim != null && sim.simFlow != null && sim.headlightsController != null)
            {
                rear = sim.headlightsController.GetPortValues().rear;
                var fuse = sim.headlightsController.PowerFuse;
                flow = sim.simFlow.TryGetPort(Flow, out var dynamo) ? dynamo.Value : fuse == null || fuse.State ? 1f : 0f;
            }
            SetPort(RearControl, rear);
            SetPort(Flow, flow);
        }

        private void SetPort(string id, float value)
        {
            if (car.SimController != null && car.SimController.simFlow != null && car.SimController.simFlow.TryGetPort(id, out var port) && port.Value != value)
                port.Value = value;
        }

        private void OnDestroy()
        {
            if (!UnloadWatcher.isUnloading) RearLights.Refresh(darkened);
        }
    }

    [HarmonyPatch(typeof(CarSpawner), "Awake")]
    internal static class Spawning
    {
        private static void Postfix(CarSpawner __instance)
        {
            BufferSquash.Forget();
            __instance.CarSpawned += car =>
            {
                if (Mod.IsAux(car) && car.GetComponent<AuxTender>() == null) car.gameObject.AddComponent<AuxTender>();
            };
            try { OfferTenderOptions(); }
            catch (Exception e) { Mod.Entry.Logger.Error("Could not offer the S282 tender options: " + e); }
        }

        /// Car Changer keeps its options per vehicle, so the S282 tender's lamps are
        /// not offered here by themselves. Options that swap the body, the hatch, the
        /// water or the coal belong to the stock tender only, Euro Tender above all.
        private static void OfferTenderOptions()
        {
            var manager = AccessTools.TypeByName("CarChanger.Game.ChangeManager");
            if (manager == null) return;
            var all = (IDictionary)AccessTools.Field(manager, "LoadedConfigs").GetValue(null);
            var stock = all.Keys.Cast<TrainCarLivery>().FirstOrDefault(l => l.id == "LocoS282B");
            var aux = Globals.G.Types.Liveries.FirstOrDefault(l => l.id == Mod.Id);
            if (stock == null || aux == null) return;

            var options = (IList)Activator.CreateInstance(all[stock].GetType());
            foreach (object option in (IList)all[stock])
                if (Fits(option)) options.Add(option);
            if (options.Count > 0) all[aux] = options;
            else all.Remove(aux);
            Mod.Entry.Logger.Log("Lamp options: " + string.Join(", ", options.Cast<object>().Select(Name)));
        }

        private static string Name(object option) => Value(option, "ModificationId") as string ?? "";

        private static bool Fits(object option)
        {
            if (option == null || Name(option) == "EuroTender") return false;
            if (Value(option, "ModificationsToActivate") is IEnumerable group) return group.Cast<object>().All(Fits);
            return option.GetType().Name == "LocoS282730BConfig" &&
                   !new[] { "HideOriginalBody", "HideOriginalHatch", "HideOriginalWater", "ReplaceCoal" }
                       .Any(field => Value(option, field) is true);
        }

        private static object Value(object target, string field) => AccessTools.Field(target.GetType(), field)?.GetValue(target);
    }

    /// The last tender carries the rear lights; whatever pulls it goes dark there.
    [HarmonyPatch(typeof(HeadlightsMainController), "RecalculatedIndexRear", MethodType.Getter)]
    internal static class RearLights
    {
        private static readonly MethodInfo Index = AccessTools.PropertyGetter(typeof(HeadlightsMainController), "RecalculatedIndexRear");
        private static readonly MethodInfo Update = AccessTools.Method(typeof(HeadlightsMainController), "UpdateHeadlights");

        private static void Postfix(TrainCar ___car, ref int __result)
        {
            if (Mod.AuxBehind(___car) != null) __result = -1;
        }

        public static void Refresh(TrainCar car)
        {
            var lights = car != null && car.SimController != null ? car.SimController.headlightsController : null;
            if (lights != null) Update.Invoke(lights, new[] { Index.Invoke(lights, null), false, true });
        }
    }

    /// Automatic lights switch off at a coupled end. The end of the engine is now
    /// the back of the last aux tender, not the hose between the tenders.
    [HarmonyPatch]
    internal static class AutomaticLights
    {
        private static IEnumerable<MethodBase> TargetMethods() =>
            new[] { typeof(AutomaticHeadlightsController), typeof(RearConnectedDualCarAutomaticHeadlightsController) }
                .Select(type => (MethodBase)AccessTools.DeclaredMethod(type, "HoseConnected"));

        private static void Postfix(AutomaticHeadlightsController __instance, bool front, TrainCar ___trainCar, ref bool __result)
        {
            if (front || !__result) return;
            var end = ___trainCar;
            if (__instance is RearConnectedDualCarAutomaticHeadlightsController && Mod.AuxBehind(end) == null)
                end = end.rearCoupler.coupledTo.train;
            var aux = Mod.AuxBehind(end);
            if (aux == null) return;
            for (; aux != null; aux = Mod.AuxBehind(end)) end = aux;
            __result = end.rearCoupler.hoseAndCock.IsHoseConnected;
        }
    }

    /// Two buffers share the squeeze between them. The oak beam does not give, so
    /// buffers that meet it are pressed back until they rest on its face.
    [HarmonyPatch(typeof(TrainBufferController), nameof(TrainBufferController.UpdateBuffers))]
    internal static class BufferSquash
    {
        private const float BeamFace = .261f;   // ahead of the front coupler rig
        private const float HeadFace = .005f;   // buffer face ahead of its anchor
        private static readonly Dictionary<BufferControllerBase, bool> beams = new Dictionary<BufferControllerBase, bool>();

        public static void Forget() => beams.Clear();

        private static bool Prefix(TrainBufferController __instance, BufferControllerBase ___otherBuffers)
        {
            if (!IsBeam(___otherBuffers)) return true;
            Press(__instance, __instance.bufferAnchorLeft, ___otherBuffers.transform);
            Press(__instance, __instance.bufferAnchorRight, ___otherBuffers.transform);
            return false;
        }

        private static bool IsBeam(BufferControllerBase buffers)
        {
            if (beams.TryGetValue(buffers, out bool beam)) return beam;
            var car = TrainCar.Resolve(buffers.gameObject);
            beam = Mod.IsAux(car) && Vector3.Dot(buffers.transform.forward, car.transform.forward) > 0f;
            return beams[buffers] = beam;
        }

        private static void Press(TrainBufferController own, Transform anchor, Transform other)
        {
            var rig = own.transform;
            var at = anchor.localPosition;
            float facing = Vector3.Dot(rig.forward, other.forward);
            if (facing > -.5f) return;
            // Along this buffer to the beam, less what a wide head loses on a curve.
            float reach = Vector3.Dot(other.TransformPoint(0f, 0f, BeamFace) - rig.TransformPoint(at.x, 0f, 0f), other.forward) / facing;
            float lean = Mathf.Sqrt(Mathf.Max(0f, 1f - facing * facing)) * own.bufferWidth * .5f;
            at.z = Mathf.Clamp(reach - lean - HeadFace, 0f, own.bufferCompressionRange);
            anchor.localPosition = at;
        }
    }
}

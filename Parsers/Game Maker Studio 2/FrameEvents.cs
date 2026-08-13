using CTFAK.CCN;
using CTFAK.Utils;
using System.Collections.Generic;
using System.Linq;
using ZelCTFTranslator.Parsers.Game_Maker_Studio_2.YYPs;
using ZelCTFTranslator.Parsers.Game_Maker_Studio_2.YYs;
using static ZelCTFTranslator.Parsers.Game_Maker_Studio_2.YYs.ObjectYY;

namespace ZelCTFTranslator.Parsers.GDevelop
{
    public class FrameEvents
    {
        public static void Add(List<GMLFile> gmlFiles, List<ProjectYYP.Resource> projResources, List<ObjectYY.RootObject> objects, GameData gameData, List<RoomYY.RootObject> rooms)
        {
            int frameCount = 0;
            foreach (var frame in gameData.frames)
            {
                if (frame == null || rooms == null || frameCount >= rooms.Count)
                {
                    frameCount++;
                    continue;
                }

                var newObj = new ObjectYY.RootObject();
                newObj.name = $"CTF_Events_{frameCount}";
                newObj.visible = false;

                var evList = new List<ObjectYY.Event>
                {
                    new ObjectYY.Event { eventNum = 0, eventType = 0 }, // Create
                    new ObjectYY.Event { eventNum = 0, eventType = 3 }  // Step
                };
                newObj.eventList = evList.ToArray();
                objects.Add(newObj);

                var newObjectRes = new ProjectYYP.Resource();
                var newObjectResID = new ProjectYYP.ResourceID();
                newObjectResID.name = newObj.name;
                newObjectResID.path = $"objects/{newObj.name}/{newObj.name}.yy";
                newObjectRes.id = newObjectResID;
                newObjectRes.order = GMS2Writer.ObjectOrder;
                GMS2Writer.ObjectOrder++;
                projResources.Add(newObjectRes);

                var createGML = new GMLFile();
                createGML.name = "Create_0";
                createGML.path = $"objects\\{newObj.name}";
                createGML.code = "timer = 0;\nstarted = false;\n";
                gmlFiles.Add(createGML);

                var stepCode = "timer += delta_time / 1000;\nif (!started) { started = true; }\n";
                if (frame.events != null && frame.events.Items != null)
                {
                    foreach (var evnt in frame.events.Items)
                    {
                        if (evnt?.Conditions == null) continue;
                        foreach (var cond in evnt.Conditions)
                        {
                            if (cond == null) continue;
                            // Timer — Every
                            if (cond.ObjectType == -4 && cond.Num == -8)
                                stepCode += "// Timer: Every (see MFA/event dump)\n";
                            // Escape / end app often lives on special object type -1
                            if (cond.ObjectType == -1)
                                stepCode += "// Special condition " + cond.Num + "\n";
                        }
                    }
                }
                stepCode += "if (keyboard_check_pressed(vk_escape)) game_end();\n";

                var stepGML = new GMLFile();
                stepGML.name = "Step_0";
                stepGML.path = $"objects\\{newObj.name}";
                stepGML.code = stepCode;
                gmlFiles.Add(stepGML);

                var room = rooms[frameCount];
                if (room.layers != null && room.layers.Length > 0)
                {
                    var instancesList = room.layers[0].instances != null
                        ? room.layers[0].instances.ToList()
                        : new List<RoomYY.Instance>();
                    var instancesOrderList = room.instanceCreationOrder != null
                        ? room.instanceCreationOrder.ToList()
                        : new List<RoomYY.InstanceCreationOrder>();

                    var newInstance = new RoomYY.Instance();
                    newInstance.name = $"inst_{GMS2Writer.NewInstanceID()}";
                    newInstance.x = 0;
                    newInstance.y = -64;
                    newInstance.colour = 16777215;
                    newInstance.objectId = new RoomYY.ObjectID
                    {
                        name = newObj.name,
                        path = newObjectResID.path
                    };
                    instancesList.Add(newInstance);

                    instancesOrderList.Add(new RoomYY.InstanceCreationOrder
                    {
                        name = newInstance.name,
                        path = $"rooms/{room.name}/{room.name}.yy"
                    });

                    room.layers[0].instances = instancesList.ToArray();
                    room.instanceCreationOrder = instancesOrderList.ToArray();
                }

                frameCount++;
            }
        }
    }
}

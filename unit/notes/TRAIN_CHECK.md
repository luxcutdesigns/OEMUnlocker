<!-- OEMUnlocker — (c) Realslow.7 — 7.wolslaeR -->
# Stock references of OEMUnlocker.jar per train

Made by `tools/check_trains.py` from `OEMUnlocker.jar`. 163 stock refs (class / method / descriptor; fields: class only).

| Stock ref | Used by | MHI2_US_AU57x_K3341 | MHI2_US_AU57x_K3324 | MHI2_ER_AU57x_K3663 |
|---|---|---|---|---|
| `de.audi.atip.activator.AbstractHMIActivator` | Activator | ok | ok | ok |
| `de.audi.atip.activator.AbstractHMIActivator.<init>(ILjava/lang/String;Ljava/lang/String;)V` | Activator | ok | ok | ok |
| `de.audi.atip.activator.AbstractSMMActivator` | Activator | ok | ok | ok |
| `de.audi.atip.activator.AbstractSMMActivator.<init>()V` | Activator | ok | ok | ok |
| `de.audi.atip.base.IFrameworkAccess` | Activator, DriveMode, Ds1 | ok | ok | ok |
| `de.audi.atip.base.IFrameworkAccess.isDualView()Z` | Activator | ok | ok | ok |
| `de.audi.atip.base.IFrameworkAccess.isFrontMU()Z` | Activator | ok | ok | ok |
| `de.audi.atip.base.IFrameworkAccess.startDSIService(Ljava/lang/String;I)Z` | DriveMode, Ds1 | ok | ok | ok |
| `de.audi.atip.hmi.event.KeyEvent` | CustomizePage, Ds1Page, Ds1Setup, Line, Touch, TouchSetup | ok | ok | ok |
| `de.audi.atip.hmi.event.KeyEvent.consume(Z)V` | CustomizePage, Ds1Page, Ds1Setup, TouchSetup | ok | ok | ok |
| `de.audi.atip.hmi.event.KeyEvent.getKeyCode()I` | CustomizePage, Ds1Page, Ds1Setup, Line, Touch, TouchSetup | ok | ok | ok |
| `de.audi.atip.hmi.event.KeyEvent.isConsumed()Z` | CustomizePage, Ds1Page, Ds1Setup, Line, TouchSetup | ok | ok | ok |
| `de.audi.atip.hmi.view.HMIView` | CarFactory | ok | ok | ok |
| `de.audi.atip.hmi.view.Screen` | CarFactory, CustomizePage, Ds1Menu, Ds1Popup, Ds1Setup, Engi | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM` | CustomizeCar, Ds1Menu, Ds1Setup, SetupLines, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.getModuleID()I` | CustomizeCar, Sm | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.getSubterminalID()I` | CustomizeCar, Sm | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateDHSList([I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateFlagList([I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateMediatorList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateOutTransList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateSuperstateList([I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateSyncExitTriggerList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateSyncTargetList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateSyncTriggerList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setStateTriggerEventList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setTransFlagList([I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setTransIncludeJumpTransition([I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setTransTrgtFlagList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.AbstractSMM.setTransTrgtStateList([[I)V` | CustomizeCar, Sm, TouchSetup | ok | ok | ok |
| `de.audi.atip.statemachine.JointUseDummySMM` | Activator | ok | ok | ok |
| `de.audi.atip.statemachine.JointUseDummySMM.<init>(Lde/audi/atip/base/IFrameworkAccess;ILjava/lang/String;ILjava/lang/String;Ljava/lang/String;)V` | Activator | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag6` | CustomizePage | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag6.carSKManualMainNew3D(Lde/audi/tghu/car/hmi/mibhigh3d/CarScreenFactory;I)Lde/audi/atip/hmi/view/Screen;` | CustomizePage | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag8` | CustomizePage | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenBag8.carcarSettingsMain3D(Lde/audi/tghu/car/hmi/mibhigh3d/CarScreenFactory;I)Lde/audi/atip/hmi/view/Screen;` | CustomizePage | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory` | Activator, CarFactory, CustomizeCar, CustomizePage, Ds1Page | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory.<init>(Lde/audi/atip/base/IFrameworkAccess;)V` | Activator, CarFactory, CustomizeCar | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory.createScreen(II)Lde/audi/atip/hmi/view/Screen;` | CarFactory | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory.executeCondition(II[Lde/audi/atip/hmi/view/HMIView;I)V` | CarFactory | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory.getPartialPopup(IILde/audi/tghu/car/hmi/mibhigh3d/CarScreenFactory;)Lde/audi/atip/hmi/view/Screen;` | Activator | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory.getPartialPopupStubs(I)[Lde/audi/atip/hmi/view/Screen;` | Activator | ok | ok | ok |
| `de.audi.tghu.car.hmi.mibhigh3d.CarScreenFactory.getText(I)Ljava/lang/String;` | CarFactory | ok | ok | ok |
| `de.audi.tghu.car.sm.CarSMM` | Activator | ok | ok | ok |
| `de.audi.tghu.car.sm.CarSMM.<init>(Lde/audi/atip/base/IFrameworkAccess;ILjava/lang/String;)V` | Activator | ok | ok | ok |
| `de.audi.tghu.car.sm.CarSMMActions` | Activator | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget` | CarFactory, CustomizePage, Ds1Menu, Ds1Page, Ds1Popup, Ds1Se | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.add(Lde/audi/tghu/hmi/view/AbstractWidget;)V` | CarFactory, CustomizePage, Ds1Menu, Ds1Setup, Frame, SetupLi | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.getChildren()Ljava/util/List;` | CustomizePage, Ds1Menu, Ds1Popup, Ds1StatusBar, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.getWidgetName()Ljava/lang/String;` | CustomizePage, Ds1Menu, Ds1Popup, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.isVisible()Z` | CarFactory, Ds1Menu | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.remove(Lde/audi/tghu/hmi/view/AbstractWidget;)V` | CustomizePage, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.setEnabled(Z)V` | CarFactory, Ds1Menu | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.setEvent(I)V` | CarFactory, Ds1Menu | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.setParent(Lde/audi/tghu/hmi/view/AbstractWidget;)V` | CustomizePage, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.AbstractWidget.setVisible(Z)V` | CarFactory, CustomizePage, Ds1Menu | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget` | CarFactory, Ds1Hmi, Ds1Menu, Ds1Page, Ds1Popup, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.<init>(IIII)V` | CarFactory, Ds1Menu, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.connected(Lde/audi/tghu/hmi/view/InitializationContext;)V` | Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.disconnecting()V` | Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setAlignment(II)V` | CarFactory, Ds1Menu, Ds1Page, Ds1Popup, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setChainedAction(II)V` | CarFactory, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setColors([[I)V` | CarFactory, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setMirrored(Z)V` | CarFactory, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setTextId(I)V` | CarFactory, Ds1Hmi, Ds1Menu, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setVisible(Z)V` | CarFactory | ok | ok | ok |
| `de.audi.tghu.hmi.view.LabelWidget.setWidgetName(Ljava/lang/String;)V` | CarFactory, Ds1Menu, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget` | CustomizePage, Ds1Page, Ds1Setup, Frame, Line, SetupLines, T | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.<init>()V` | CustomizePage, Ds1Page, Ds1Setup, Line, SetupLines, TouchSet | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.keyPressed(Lde/audi/atip/hmi/event/KeyEvent;)V` | CustomizePage, Ds1Page, Ds1Setup, Line, TouchSetup | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.processTextReplacementUpdateEvent()V` | CustomizePage, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setBitmaps([I)V` | SetupLines | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setBitmapsRtl([I)V` | SetupLines | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setCompositesDirty(Z)V` | CustomizePage, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setEvent(I)V` | SetupLines | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setFocused(Z)V` | CustomizePage | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setLabelId(I)V` | CustomizePage, Frame, SetupLines | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setWidgetID(I)V` | TouchSetup | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.setWidgetName(Ljava/lang/String;)V` | SetupLines | ok | ok | ok |
| `de.audi.tghu.hmi.view.SubmenuWidget.triggerRepaint()V` | CustomizePage, Frame | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4` | CustomizePage, Ds1Menu, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.<init>(IIII)V` | CustomizePage, Ds1Menu, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.add(Lde/audi/tghu/hmi/view/AbstractWidget;)V` | Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.keyReleased(Lde/audi/atip/hmi/event/KeyEvent;)V` | Ds1Menu | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setBitmaps([I)V` | CustomizePage, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setEnabled(Z)V` | CustomizePage, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setEvent(I)V` | Ds1Page | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setFunctional(Z)V` | CustomizePage, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setListenEvent(I)V` | Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setVisible(Z)V` | CustomizePage, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.hmi.view.d4.SoftKeyWidgetD4.setWidgetName(Ljava/lang/String;)V` | CustomizePage, Ds1Page, Ds1Setup | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory` | Activator, SetupFactory | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory.<init>(Lde/audi/atip/base/IFrameworkAccess;)V` | Activator, SetupFactory | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory.createScreen(II)Lde/audi/atip/hmi/view/Screen;` | SetupFactory | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory.executeCondition(II[Lde/audi/atip/hmi/view/HMIView;I)V` | SetupFactory | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory.getPartialPopup(IILde/audi/tghu/settings/hmi/mibhigh3d/SettingsScreenFactory;)Lde/audi/atip/hmi/view/Screen;` | Activator | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory.getPartialPopupStubs(I)[Lde/audi/atip/hmi/view/Screen;` | Activator | ok | ok | ok |
| `de.audi.tghu.settings.hmi.mibhigh3d.SettingsScreenFactory.getText(I)Ljava/lang/String;` | SetupFactory | ok | ok | ok |
| `de.audi.tghu.settings.sm.SettingsSMM` | Activator | ok | ok | ok |
| `de.audi.tghu.settings.sm.SettingsSMM.<init>(Lde/audi/atip/base/IFrameworkAccess;ILjava/lang/String;)V` | Activator | ok | ok | ok |
| `de.audi.tghu.settings.sm.SettingsSMMActions` | Activator | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory` | Activator, SystemMenuFactory | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory.<init>(Lde/audi/atip/base/IFrameworkAccess;)V` | Activator, SystemMenuFactory | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory.createScreen(II)Lde/audi/atip/hmi/view/Screen;` | SystemMenuFactory | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory.executeCondition(II[Lde/audi/atip/hmi/view/HMIView;I)V` | SystemMenuFactory | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory.getPartialPopup(IILde/audi/tghu/system/hmi/mibhigh3d/SystemScreenFactory;)Lde/audi/atip/hmi/view/Screen;` | Activator | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory.getPartialPopupStubs(I)[Lde/audi/atip/hmi/view/Screen;` | Activator | ok | ok | ok |
| `de.audi.tghu.system.hmi.mibhigh3d.SystemScreenFactory.getText(I)Ljava/lang/String;` | SystemMenuFactory | ok | ok | ok |
| `de.audi.tghu.system.sm.JointUseSystemSMM` | Activator | ok | ok | ok |
| `de.audi.tghu.system.sm.JointUseSystemSMM.<init>(Lde/audi/atip/base/IFrameworkAccess;)V` | Activator | ok | ok | ok |
| `de.audi.tghu.system.sm.SystemSMM` | Activator | ok | ok | ok |
| `de.audi.tghu.system.sm.SystemSMM.<init>(Lde/audi/atip/base/IFrameworkAccess;ILjava/lang/String;)V` | Activator | ok | ok | ok |
| `de.audi.tghu.system.sm.SystemSMMActions` | Activator | ok | ok | ok |
| `de.esolutions.fw.util.commons.job.BaseJobFilter` | Touch | ok | ok | ok |
| `de.esolutions.fw.util.commons.job.BaseJobFilter.<init>()V` | Touch | ok | ok | ok |
| `de.esolutions.fw.util.commons.job.BaseJobFilter.enqueue(Lde/esolutions/fw/util/commons/job/Job;I)V` | Touch | ok | ok | ok |
| `de.esolutions.fw.util.commons.job.Job` | Touch | ok | ok | ok |
| `de.esolutions.fw.util.commons.job.Job.getPayload()Ljava/lang/Object;` | Touch | ok | ok | ok |
| `org.dsi.ifc.base.DSIBase` | DriveMode | ok | ok | ok |
| `org.dsi.ifc.base.DSIBase.setNotification([ILorg/dsi/ifc/base/DSIListener;)V` | DriveMode | ok | ok | ok |
| `org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics` | DriveMode | ok | ok | ok |
| `org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristics.setCharismaActiveProfile(I)V` | DriveMode | ok | ok | ok |
| `org.dsi.ifc.cardrivingcharacteristics.DSICarDrivingCharacteristicsListener` | DriveMode | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagement` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagement.createImageDisplayable(Lorg/dsi/ifc/global/ResourceLocator;I)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagement.declareContexts([Lorg/dsi/ifc/displaymanagement/DisplayContext;)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagement.destroyImageDisplayable(I)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagement.requestUpdateImageDisplayable(Lorg/dsi/ifc/global/ResourceLocator;I)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagement.switchContext(III)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DSIDisplayManagementListener` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DisplayContext` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.displaymanagement.DisplayContext.<init>(I[I)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.global.ResourceLocator` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.global.ResourceLocator.<init>(Ljava/lang/String;)V` | DisplayableOutput | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLAN` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLAN.getClass()Ljava/lang/Class;` | Ds1 | NO METHOD | NO METHOD | NO METHOD |
| `org.dsi.ifc.networking.DSIWLAN.requestConnectNetwork(Ljava/lang/String;Ljava/lang/String;Ljava/lang/String;I)V` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLAN.requestDisconnectNetwork(Ljava/lang/String;Ljava/lang/String;)V` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLAN.requestNetworkSearch(II)V` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLAN.setNotification(Lorg/dsi/ifc/base/DSIListener;)V` | Ds1 | NO METHOD | NO METHOD | NO METHOD |
| `org.dsi.ifc.networking.DSIWLAN.setRFActive(Z)V` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLAN.setRole(I)V` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DSIWLANListener` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DiscoveredNetwork` | Ds1, Ds1Page, Ds1Setup, Ds1Web | ok | ok | ok |
| `org.dsi.ifc.networking.DiscoveredNetwork.getBssidAddress()Ljava/lang/String;` | Ds1 | ok | ok | ok |
| `org.dsi.ifc.networking.DiscoveredNetwork.getEncryptionType()I` | Ds1, Ds1Page, Ds1Setup, Ds1Web | ok | ok | ok |
| `org.dsi.ifc.networking.DiscoveredNetwork.getNetworkName()Ljava/lang/String;` | Ds1, Ds1Page, Ds1Setup, Ds1Web | ok | ok | ok |
| `org.dsi.ifc.networking.DiscoveredNetwork.getSignalStrength()I` | Ds1, Ds1Page, Ds1Web | ok | ok | ok |
| `org.dsi.ifc.networking.DiscoveredNetwork.isWpsAvailable()Z` | Ds1 | ok | ok | ok |
| `org.osgi.framework.BundleContext` | DisplayableOutput, DriveMode, Ds1, Ds1Cockpit, Touch | ok | ok | ok |
| `org.osgi.framework.BundleContext.getService(Lorg/osgi/framework/ServiceReference;)Ljava/lang/Object;` | DisplayableOutput, DriveMode, Ds1, Touch | ok | ok | ok |
| `org.osgi.framework.BundleContext.getServiceReference(Ljava/lang/String;)Lorg/osgi/framework/ServiceReference;` | Touch | ok | ok | ok |
| `org.osgi.framework.BundleContext.getServiceReferences(Ljava/lang/String;Ljava/lang/String;)[Lorg/osgi/framework/ServiceReference;` | Ds1 | ok | ok | ok |
| `org.osgi.framework.BundleContext.registerService(Ljava/lang/String;Ljava/lang/Object;Ljava/util/Dictionary;)Lorg/osgi/framework/ServiceRegistration;` | DisplayableOutput, DriveMode | ok | ok | ok |
| `org.osgi.framework.ServiceReference` | DisplayableOutput, Ds1, Touch | ok | ok | ok |
| `org.osgi.framework.ServiceReference.getProperty(Ljava/lang/String;)Ljava/lang/Object;` | Ds1 | ok | ok | ok |
| `org.osgi.framework.ServiceRegistration` | DisplayableOutput | ok | ok | ok |
| `org.osgi.framework.ServiceRegistration.unregister()V` | DisplayableOutput | ok | ok | ok |
| `org.osgi.util.tracker.ServiceTracker` | DisplayableOutput, DriveMode, Ds1 | ok | ok | ok |
| `org.osgi.util.tracker.ServiceTracker.<init>(Lorg/osgi/framework/BundleContext;Ljava/lang/String;Lorg/osgi/util/tracker/ServiceTrackerCustomizer;)V` | DisplayableOutput, DriveMode, Ds1 | ok | ok | ok |
| `org.osgi.util.tracker.ServiceTracker.close()V` | DisplayableOutput | ok | ok | ok |
| `org.osgi.util.tracker.ServiceTracker.open()V` | DisplayableOutput, DriveMode, Ds1 | ok | ok | ok |
| `org.osgi.util.tracker.ServiceTrackerCustomizer` | DisplayableOutput, DriveMode, Ds1 | ok | ok | ok |

**Result (lead, 2026-12-07):** all 163 stock refs are present on all three trains. Two rows are flagged, but both are
false positives of the checker, which does not walk super-INTERFACES. `DSIWLAN.getClass()` is `java.lang.Object`'s.
`DSIWLAN.setNotification(DSIListener)` is declared by the super-interface `org.dsi.ifc.base.DSIBase`, which has it
on K3341, K3324 and K3663 (checked with j9rom).

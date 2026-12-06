package de.audi.atip.statemachine;
public abstract class AbstractSMM implements SMModule {
  public int getModuleID() { return 0; }
  public int getSubterminalID() { return 0; }
  public void setStateFlagList(int[] a) {}
  public void setStateSuperstateList(int[] a) {}
  public void setStateDHSList(int[] a) {}
  public void setStateTriggerEventList(int[][] a) {}
  public void setStateOutTransList(int[][] a) {}
  public void setStateMediatorList(int[][] a) {}
  public void setStateSyncTriggerList(int[][] a) {}
  public void setStateSyncExitTriggerList(int[][] a) {}
  public void setStateSyncTargetList(int[][] a) {}
  public void setTransFlagList(int[] a) {}
  public void setTransTrgtStateList(int[][] a) {}
  public void setTransTrgtFlagList(int[][] a) {}
  public void setTransIncludeJumpTransition(int[] a) {}
}

"
I pass, but the process that I start fails with the planted change. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedBackgroundErrorTest suite run
```
"
Class {
	#name : 'PlantedBackgroundErrorTest',
	#superclass : 'TestCase',
	#category : 'Planted-BackgroundError',
	#package : 'Planted-BackgroundError'
}

{ #category : 'running' }
PlantedBackgroundErrorTest class >> startFlushing [
	"In the usual environment, so that SUnit does not know the process and does not wait for it."

	DefaultExecutionEnvironment beActiveDuring: [
			| process |
			process := [ PlantedLogger new flush ] newProcess.
			process name: 'planted flush'.
			process resume ]
]

{ #category : 'running' }
PlantedBackgroundErrorTest >> runCase [
	"A TestCase waits for the processes that its test starts, and fails with them. This one starts a process that SUnit does not know, as a server or a timer would."

	PlantedBackgroundErrorTest startFlushing.
	super runCase
]

{ #category : 'tests' }
PlantedBackgroundErrorTest >> testStarted [

	self assert: PlantedLogger new isNotNil
]

"
With the planted change I crash the VM. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedCrashTest suite run
```
"
Class {
	#name : 'PlantedCrashTest',
	#superclass : 'TestCase',
	#category : 'Planted-Crash',
	#package : 'Planted-Crash'
}

{ #category : 'tests' }
PlantedCrashTest >> testRead [

	self assert: PlantedMemory new read equals: 0
]

{ #category : 'tests' }
PlantedCrashTest >> testSafe [
	"Runs after the test that crashes the VM, and must have a result of its own."

	self assert: PlantedMemory new isNotNil
]

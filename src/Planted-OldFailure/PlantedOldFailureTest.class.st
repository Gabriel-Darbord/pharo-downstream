"
I fail with the planted change and without it. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedOldFailureTest suite run
```
"
Class {
	#name : 'PlantedOldFailureTest',
	#superclass : 'TestCase',
	#category : 'Planted-OldFailure',
	#package : 'Planted-OldFailure'
}

{ #category : 'tests' }
PlantedOldFailureTest >> testAnswer [

	self assert: 6 * 7 equals: 41
]

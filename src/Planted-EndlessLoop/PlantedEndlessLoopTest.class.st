"
I use a loop that has no end with the planted change. The time limit of SUnit stops it. `evaluation/planted.json` says what the tool must report about me.

```smalltalk
PlantedEndlessLoopTest suite run
```
"
Class {
	#name : 'PlantedEndlessLoopTest',
	#superclass : 'TestCase',
	#category : 'Planted-EndlessLoop',
	#package : 'Planted-EndlessLoop'
}

{ #category : 'tests' }
PlantedEndlessLoopTest >> testToTheEnd [

	| counter |
	counter := PlantedCounter new.
	[ counter atEnd ] whileFalse: [ counter next ].
	self assert: counter atEnd
]
